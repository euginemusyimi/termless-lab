# Lab Task Debrief — Restricting the SERVERS VLAN (and testing from the wrong machine)

## 0. Task identifier

**Date:** 2026-10-28 to 2026-10-29
**Task/lab name:** Replace the allow-all rule on VLAN 20 with specific rules, keeping DC01 and the NetBird router working
**Related project:** Termless Lab inter-VLAN segmentation (follows the WORKSTATIONS debrief)
**Time spent:** (fill in)

---

## 1. What was I trying to do?

Make SERVERS (VLAN 20) internet-only apart from what it needs: DNS and ping to its own gateway, and a temporary rule letting the NetBird router reach the internal networks. DC01 and every other server must not be able to start connections to the MGMT, WORKSTATIONS or DMZ VLANs, and no host on VLAN 20 may reach the firewall's web GUI.

---

## 2. What did I actually do?

1. Snapshotted the OPNsense VM and downloaded a config backup.
2. Checked DC01's DNS forwarders (`10.10.20.1` and `192.168.0.1`), so both stay reachable.
3. Created the alias `NetBird_Router` (10.10.20.50) and corrected `Internal_Nets` so each entry is a proper `/24` network.
4. Added rules: SERVERS to its gateway address for DNS and ping, NetBird router to internal networks (temporary, logged), block SERVERS to `Internal_Nets` (logged), block SERVERS to the firewall GUI (logged).
5. Tested from DC01, the Windows client, the Ubuntu admin machine and the NetBird router VM.

```
Get-DnsServerForwarder                    # DC01: 10.10.20.1, 192.168.0.1
ping 10.10.10.1                           # DC01: times out (blocked)
curl -k -s -o /dev/null -w "%{http_code}\n" --max-time 5 https://10.10.20.1
sudo nmap -Pn -p 53,80,443 10.10.20.1     # from the router VM
```

---

## 3. What broke — on purpose or not?

**Broke on purpose? (Y/N):** N

**What was the failure signature?** A test I expected to fail succeeded: `curl` to the firewall GUI returned the login page, and nmap showed 80 and 443 open.

**How did I diagnose it?** I exported the rules and read their order and fields, then asked which machine ran the test. Both Ubuntu VMs share a hostname, so the prompt did not tell them apart.

**Root cause:** I ran the test on the **admin VM (VLAN 30, 10.10.30.10)**, not the NetBird router VM (VLAN 20). The admin host is deliberately allowed to reach the GUI. The same mistake made the `ping 10.10.30.10` test meaningless, because the admin VM was pinging itself.

**Fix:** None needed for the rules. I re-ran the tests on the right VM (VM 108, `10.10.20.50`, confirmed with `ip -br a`).

### Evidence (screenshots)

![DC01 tests after the SERVERS rules](../images/active-directory/dc01-servers-rule-tests.png){ width="760" }
*Figure: DC01 reaches its gateway, the internet and DNS, but pings to the MGMT and WORKSTATIONS gateways time out.*

![NetBird router VM tests](../images/nmap/servers-router-vm-after-rules.png){ width="760" }
*Figure: from the router VM: curl to the GUI times out (exit code 28), nmap shows 53 open and 80/443 filtered, ping to the admin VM works via the temporary NetBird rule. The MAC line is redacted.*

![Live View showing a SERVERS block](../images/opnsense/live-view-servers-block-2026-10-29.png){ width="760" }
*Figure: Live View (`action contains block`): the SERVERS block label appears for DC01's NetBIOS broadcast to 10.10.20.255. That is harmless noise, and it shows logging works.*

---

## 4. What would I do differently next time?

- Confirm which machine a test is running on (`ip -br a`) before reading a result, especially when VMs share a hostname. Give each VM a distinct hostname.
- Test a rule from both sides: from a host that should be allowed and from one that should be blocked.
- Create rules on the interface tab instead of Floating, so the list matches what it does.
- Keep the NetBird router rule temporary and narrow it once I know what remote users need.

---

## 5. Real-world context

Named public incident: **not found yet.**

**Connection:** Mixing up the test source is a common cause of "the firewall rule does not work" tickets. Hostnames, cloned VMs and shared terminals make it easy to run a test from the wrong place.

---

## 6. Explain it to a junior colleague

I wanted to prove a firewall rule blocked access from servers to the firewall's admin page, but I ran the test from a machine that is deliberately allowed in. The result looked like a failure and cost me an hour. The fix was not a rule at all: I checked which machine I was on and ran the test from the right one, and it behaved as designed.

---

## 7. Variation test

**Variable changed:** the machine the test runs from (admin VM on VLAN 30, then the NetBird router on VLAN 20).
**Result:** from VLAN 30 the GUI loads (allowed on purpose); from VLAN 20 it is blocked (curl exit 28, 80/443 filtered). DC01 reaches only its gateway and the internet, and the Windows client still verifies the domain (`nltest /sc_verify` succeeded).

---

## 8. Tags

`#segmentation` `#test-the-right-source` `#firewall-rule-order` `#aliases` `#logging` `#active-directory` `#hostname-collision`
