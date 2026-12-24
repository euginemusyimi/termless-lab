# Lab Task Debrief — Time for the domain controller: a Floating block above my NTP pass rules

## 0. Task identifier

**Date:** 2026-12-10 to 2026-12-15
**Task/lab name:** Get DC01 and a domain-joined Windows client onto correct time through the OPNsense rules
**Related project:** Termless Lab inter-VLAN segmentation (follows the [SERVERS](debrief-servers-segmentation.md), [WORKSTATIONS](debrief-workstation-segmentation.md) and [DMZ](debrief-dmz-segmentation.md) debriefs)
**Time spent:** (fill in)

---

## 1. What was I trying to do?

Make the domain controller's clock right and keep it right, and make a domain-joined Windows client take its time from the domain controller. Kerberos fails when clocks drift more than five minutes apart, and DC01 was hours out. The SERVERS VLAN's NTP request to the firewall was being blocked.

---

## 2. What did I actually do?

1. Fixed DC01's time zone, which accounted for a three-hour error.
2. Read Live View for UDP 123 from `10.10.20.10`. It showed a block, labelled with my Floating rule "Block SERVERS to other VLANs".
3. Exported the rules to CSV and read the `interface` column. Rules with an empty interface were Floating; rules with one interface were interface rules.
4. Found that every NTP pass rule I had made for SERVERS carried `interface = opt2`, so it sat in the SERVERS tab and was evaluated after the Floating block.
5. Cleaned up the duplicates (several NTP rules at sequences 500, 1600 and 1650, one disabled, one TCP-only).
6. Cloned the working WORKSTATIONS Floating NTP rule, changed the source to SERVERS network and the destination to *This Firewall*, set the sequence below the block, and left the Interface field **empty**.
7. Fixed two rules that had `ntp` in the *Source port* field and nothing in *Destination port* (DMZ and MGMT).
8. Pointed DC01 at external time instead of the firewall, as the domain's time root.
9. On the Windows client: set the time zone, started the Windows Time service, set it to Automatic, switched it to the domain hierarchy and resynced.

```
# DC01 (PDC emulator): external time source
w32tm /config /manualpeerlist:"time.cloudflare.com,0x8 pool.ntp.org,0x8" /syncfromflags:manual /reliable:yes /update
Restart-Service w32time
w32tm /resync /rediscover
w32tm /query /status          # Source: time.cloudflare.com, Stratum 4

# Domain-joined Windows client
tzutil /s "Eastern Standard Time"
net start w32time
Set-Service w32time -StartupType Automatic
w32tm /config /syncfromflags:domhier /update
w32tm /resync /rediscover
w32tm /query /status          # Source: DC01.TermlessSolution.local, Leap Indicator 0
```

---

## 3. What broke — on purpose or not?

**Broke on purpose? (Y/N):** N

**What was the failure signature?** DC01 `w32tm` reported that no time data was available. Live View showed red block rows for UDP 123 from `10.10.20.10`. Rules I had just created never changed the result. A client with the wrong time zone and a stopped Windows Time service reported `0x80070426` and later "Local CMOS Clock, not synchronized".

**How did I diagnose it?** The Live View label named the rule that fired, so I stopped guessing. The CSV export showed why my pass rules lost. On this version the rules page and export put a rule under "Floating" only when its Interface field is empty (or has several entries), and Floating rules are evaluated before interface rules whatever the sequence number. Dead ends: I added more NTP rules instead of reading the log, deleted the one rule that worked, and misread old red rows in Live View as current failures. The rows were from before the fix, and DC01 stopped asking the firewall once it synced externally.

**Root cause:** A Floating quick block ("Block SERVERS to other VLANs", sequence 1750) was above every pass rule I had written for SERVERS, and those rules were interface rules, so they could never beat it. Separately, two rules had the port in the wrong field. The Windows client had a wrong time zone and a stopped service on top.

**Fix:** A Floating pass rule for SERVERS network to *This Firewall* on UDP `ntp`, interface empty, sequence below the block, logging on. The rule list went from duplicates to six NTP rules. DC01 now syncs externally. The client syncs from DC01 (stratum 3, last successful sync 9:22 PM on 2026-12-15, source `DC01.TermlessSolution.local`).

Caveat on the rule model: I inferred it from my own export and screenshots. I have not checked it against OPNsense documentation, so treat it as how this installation behaved.

---

## 4. What would I do differently next time?

- Read the Live View label first. It names the rule, and that ends the guessing.
- Export the rules and read the `interface` column and the sequence before adding any rule. Duplicates make the evidence harder to read.
- Set the protocol to UDP before entering a destination port. `any` produces "Destination ports are only valid for tcp or udp".
- Put the port in *Destination port*. A rule with `ntp` as the source port matches almost nothing.
- Check the time zone and the service state on a client before blaming the firewall.
- Download a configuration backup before editing rules, and keep it out of the repository.

**AI assistance — what did it get wrong or leave stale?** I was told to set the Interface field to SERVERS when creating a Floating rule. That makes it an interface rule, so it could never beat the Floating block, and my rules kept "going to interfaces". Earlier the assistant also explained the block as if an interface-tab pass rule could beat a Floating quick block, and assumed sequence 2011 when the rule was at 1750. Its NetBird test was also weak: it had me ping DC01 from the router, which sits on the same subnet, so the firewall never saw the traffic. Each time the real answer was in my own export or Live View, not in the advice.

---

## 5. Real-world context

Named public incident: **not found yet.**

**Connection:** Clock drift is a standard cause of Kerberos and certificate failures in Windows domains, and an ordering mistake in a firewall rule set is a standard way for an intended allow to be overridden. I have not yet linked one documented outage that shows either.

---

## 6. Explain it to a junior colleague

Windows domains need every machine's clock to agree within five minutes, or logins start failing. The domain controller is the clock everyone follows, and it needs a source outside the domain. My firewall had a broad block above my rule allowing the time request, so the request never got through. The firewall evaluates the whole list from the top, and a rule only counts if it is above the block. I fixed it by putting the allow rule in the right place and reading the log to see which rule fired.

---

## 7. Variation test

**Variable changed:** the time source for DC01 (firewall first, then external servers), and the client's source (firewall address, then the domain hierarchy).
**Result:** DC01 syncs from `time.cloudflare.com` and the client from DC01. Not yet tested: stopping the DC01 service and watching the client go stale, moving a client's clock by ten minutes and reading the Kerberos error, and re-checking DC01's root dispersion (it was 13.36 s right after the change and 7.86 s on the client, both expected to fall).

**Checked on 15 Dec 2026 (late):**

- The firewall's own Network Time service has Interfaces set to *All (recommended)*, and its Status page shows one active stratum-1 peer and four candidates, all reachable (Reach 377, offsets under 1 ms).
- The `AD_UDP_Ports` alias was not opened, but the client's sync from DC01 over UDP 123 proves the path is allowed.
- The client was renamed `WINCLIENT4` (Proxmox name Windowsclient4) and still reports DC01 as its source. I have not yet run `Test-ComputerSecureChannel` after the rename.
- A configuration backup was downloaded on 15 Dec 2026. I reported its name and I keep it outside the repository; the assistant has not seen the file or its location.

**Found while checking, not fixed:** Live View filtered on `10.10.20.50` (the NetBird router) shows UDP 51820 from the router to `10.10.30.101` blocked by *Block SERVERS to other VLANs*, and the reply blocked by *Block WS to other VLANs*. `10.10.30.101` is the Windows client, which runs the NetBird service (running, automatic start). Port 51820 is WireGuard's default port, so I think this was a direct peer connection being refused; I have not confirmed that in NetBird's own status output. The rows were about 45 minutes old, so it was a one-off. The temporary NetBird rule at sequence 1911 sits below the block and did not match. No rule was changed. 

**Resolved on 16 Dec 2026.** `netbird status -d` on the client shows the peer connection as **Relayed**, through a NetBird relay server on port 443, with a WireGuard handshake seconds old and no direct candidate pair. So the direct attempt was blocked and NetBird fell back to the relay, as I expected. I decided to accept relay mode and not open UDP 51820 between SERVERS and WORKSTATIONS: it keeps the VLAN separation intact and the traffic still works. Side findings from the same output: the client's NetBird agent is 0.80.0 with 0.85.1 available; the login session expires in 24 hours, so remote access will drop until I log in again unless I turn expiry off for the infrastructure peers; an old phone peer is still registered in the account; and the NetBird name of this client still shows the pre-rename Windows name.

---

---

## 8. Tags

`#ntp` `#kerberos` `#clock-skew` `#firewall-rule-order` `#floating-rules` `#live-view` `#pdc-emulator` `#active-directory` `#windows-time` `#test-the-right-source`
