# Lab Task Debrief — Restricting the WORKSTATIONS VLAN (a ping rule that matched everything)

## 0. Task identifier

**Date:** 2026-10-25 to 2026-10-27
**Task/lab name:** Replace the allow-all rule on VLAN 30 with specific rules (DNS, GUI from one admin host, Active Directory to DC01 only, block everything else internal)
**Related project:** Termless Lab inter-VLAN segmentation
**Time spent:** (fill in)

---

## 1. What was I trying to do?

Until now every VLAN had an "allow to anywhere (testing)" rule, so there was no real segmentation. I started with WORKSTATIONS (VLAN 30): clients may use DNS on the firewall, join and use the domain controller on AD ports only, reach the internet, and nothing else internal. One admin host keeps access to the firewall GUI.

---

## 2. What did I actually do?

1. Took a Proxmox snapshot of OPNsense and downloaded a config backup.
2. Created aliases: `DC01_Host`, `AD_TCP_Ports`, `AD_UDP_Ports`, `Admin_Host`, `Internal_Nets` (the four VLAN subnets).
3. Pinned the admin VM to `10.10.30.10` with a Kea DHCP reservation outside the pool.
4. Added rules in order: DNS to the firewall, ping the firewall, admin host to GUI, AD TCP and UDP to DC01, ping DC01, block GUI, block everything else internal.
5. Tested from the Windows client and the Ubuntu admin VM, then exported the rules as CSV to check them.

---

## 3. What broke — on purpose or not?

**Broke on purpose? (Y/N):** N

**What was the failure signature?** `ping 10.10.20.50` from VLAN 30 still succeeded after the block rule was added, so the block did not seem to work. Live View showed no VLAN 30 blocks at all.

**How did I diagnose it?** I exported the rules as CSV and read the columns instead of the GUI. Two things were wrong:
- The "ping DC01" rule had destination `any` instead of the DC01 alias, so it passed ICMP to every host before the block rule was reached.
- The `log` column was `0` on the block rules, so nothing was written to Live View.

**Root cause:** One wrong destination field (`any`) in a Quick rule that sits above the block rule, plus logging switched off.

**Fix:** Set the ping rule's destination to `DC01_Host` and ticked **Log** on both block rules.

### Evidence (screenshots)

![Live View showing WORKSTATIONS blocks](../images/opnsense/live-view-workstations-blocks-2026-10-27.png){ width="760" }
*Figure: Live View filtered on `action contains block`: ICMP from 10.10.30.10 to 10.10.20.50 blocked by "Block WS to other VLANs".*

![Ping results from the admin VM](../images/ubuntu-dns/ping-mgmt-gateway-allowed.png){ width="760" }
*Figure: The ping to 10.10.20.50 shows 99 sent and 0 received (blocked). The ping to 10.10.10.1 (the MGMT gateway) still succeeds, which is correct: the firewall's own addresses match "This Firewall" in the ping rule, not the VLAN block.*

**Results after the fix:**
- Ping to 10.10.20.50: 100% loss (blocked).
- Ping to DC01 (10.10.20.10): works.
- Ping to 10.10.10.1: works, because rule "WS ping firewall" uses destination *This Firewall*, which covers every address the firewall owns, not just the VLAN 30 gateway.
- From the Windows client: ports 389 and 445 to DC01 succeed, port 443 to the firewall fails, port 5985 to DC01 fails.

---

## 4. What would I do differently next time?

- Export the rules and read them after every change instead of trusting the form. A wrong dropdown value is easy to miss.
- Turn on Log on block rules when creating them, so a test produces visible evidence straight away.
- Use *WORKSTATIONS address* (the interface's own address) instead of *This Firewall* for DNS and ping rules if I do not want clients reaching the firewall's other interfaces.
- Create the rules on the interface tab, not Floating, so the rule list matches what it does.

---

## 5. Real-world context

Named public incident: **not found yet.**

**Connection:** "Allow all, then block a few things" is a common starting point on small networks. Moving to "allow only what is needed" depends on rule order and exact fields, and a single over-broad pass rule defeats the rule below it.

---

## 6. Explain it to a junior colleague

A firewall reads rules from the top and stops at the first match. I wrote a rule meant to allow pinging one server, but I left the destination as "anywhere", so it allowed pinging every server and the block rule underneath never got a turn. Reading the exported rules showed the mistake at once. After fixing it, the logs showed the blocks, which is the proof.

---

## 7. Variation test

**Variable changed:** destination of the ICMP rule from `any` to `DC01_Host`.
**Result:** ping to 10.10.20.50 changed from success to 100% loss; ping to DC01 still works. Windows client re-test on 28 Oct: ping to 10.10.20.50 100% loss, port 5985 to DC01 failed, port 389 succeeded. Next: repeat the same pattern on SERVERS and DMZ.

![Windows client re-test](../images/active-directory/workstation-retest-ports.png){ width="760" }
*Figure: after the fix: the ping to 10.10.20.50 times out, WinRM (5985) to DC01 is blocked, LDAP (389) works.*

---

## 8. Tags

`#firewall-rule-order` `#least-privilege` `#segmentation` `#active-directory-ports` `#kea-reservation` `#aliases` `#logging` `#verify-with-evidence`
