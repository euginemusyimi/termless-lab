# Lab Task Debrief — OPNsense admin GUI still reachable from the SERVERS VLAN

## 0. Task identifier

**Date:** 2026-10-12 (first scan) to 2026-10-24 (fix verified)
**Task/lab name:** Use Nmap to check what the firewall actually exposes, then fix the SERVERS rule meant to hide the OPNsense web GUI
**Related project:** Termless Lab network segmentation hardening
**Time spent:** (fill in)

---

## 1. What was I trying to do?

Stop hosts on the SERVERS VLAN (10.10.20.0/24) from reaching the OPNsense admin GUI on ports 80 and 443, while still allowing DNS (port 53) from the firewall. I wanted proof from a scan, not just a rule that looks right.

---

## 2. What did I actually do?

1. **12 Oct, baseline.** From `netbird-router` on VLAN 20: `sudo nmap -sV 10.10.20.1`. Result: 997 ports filtered; **53, 80 and 443 open**.
2. Created a port alias `OPNsense_GUI_Ports` (80, 443) and a rule intended to block SERVERS net to *This Firewall* on those ports.
3. **13 Oct, re-scan.** 80 and 443 were **still open**, so the rule was not doing what I intended.
4. **19 Oct, inspected the rule.** Opened the rule list and the rule's edit page.

```
sudo nmap -sV 10.10.20.1                 # baseline: 53, 80, 443 open
sudo nmap -sV -p 53,80,443 10.10.20.1    # focused re-test after each change
```

---

## 3. What broke — on purpose or not?

**Broke on purpose? (Y/N):** N

**What was the failure signature?** The scan result did not change after the rule was added.

**How did I diagnose it?** I stopped assuming the rule worked and read it: where it lives (Floating, not the SERVERS interface tab), its Action, direction, protocol, source, destination and port alias.

**Root cause:** The rule's **Action is `Pass`, not `Block`**. It is a *Floating* rule with **Quick** enabled, so it is evaluated first and explicitly allows the traffic I meant to stop.

### Evidence (screenshots)

![Floating rules list showing the GUI rule](../images/opnsense/firewall-rules-floating-gui-rule.png){ width="760" }
*Figure: Firewall → Rules → Floating: the rule for SERVERS to This Firewall using the `OPNsense_GUI_Ports` alias.*

![Rule edit page with Action set to Pass](../images/opnsense/edit-rule-action-pass.png){ width="760" }
*Figure: Rule editor: Action **Pass**, Quick checked, Direction In, IPv4 TCP, source SERVERS net, destination This Firewall.*

![Alias OPNsense_GUI_Ports](../images/opnsense/alias-opnsense-gui-ports.png){ width="760" }
*Figure: Alias `OPNsense_GUI_Ports` (type Port(s)) containing 80 and 443.*

![Live View with no GUI traffic in the window](../images/opnsense/live-view-no-gui-traffic.png){ width="760" }
*Figure: Firewall → Log Files → Live View on 19 Oct: only DHCP, DNS and IPv6 ICMP passes in this window. I will capture a Block entry for ports 80/443 after the fix.*

**Fix:** edited the rule, set **Action = Block**, kept Quick, saved and applied the changes.

**Fix result (24 Oct, from `netbird-router` on VLAN 20):**

```
sudo nmap -sV -p 53,80,443 10.10.20.1
53/tcp   open      domain  Unbound 1.26.0
80/tcp   filtered  http
443/tcp  filtered  https
```

![Nmap after the fix](../images/nmap/nmap-after-fix-2026-10-24.png){ width="760" }
*Figure: 24 Oct 16:28: DNS (53) still open; 80 and 443 now filtered. The MAC address line is redacted.*

![Live View after the fix](../images/opnsense/live-view-after-fix-2026-10-24.png){ width="760" }
*Figure: Live View during the same session: DNS from the SERVERS side passes as intended. The window does not show a Block line for 80/443 (the visible block is an unrelated WAN IGMP entry), so the scan is my proof. A Block entry can be captured by filtering `action contains block` and re-running the scan.*

Still to confirm: that the GUI opens from the WORKSTATIONS VLAN.

---

## 4. What would I do differently next time?

- After adding any rule, test it with the tool that proves the effect (Nmap, Live View) in the same sitting.
- Prefer interface rules over Floating rules unless I need direction or multi-interface matching, because Floating rules with Quick override everything below them.
- Read the Action field first when a block rule seems to do nothing.

---

## 5. Real-world context

Named public incident: **not found yet.**

**Connection:** Exposed management interfaces are a routine finding in network assessments, and misread rule order or action fields are a common reason a "block" rule has no effect. See OPNsense's documentation on [firewall rule processing](https://docs.opnsense.org/manual/firewall.html) for how floating and interface rules are evaluated.

---

## 6. Explain it to a junior colleague

A firewall rule is only as good as its action and where it sits in the list. I wrote a rule to keep one group of computers away from the firewall's admin page, but I set it to "allow" and placed it where it is checked first. The scan told me the truth: the page was still open. Changing the action to "block" and re-scanning is the proof that the rule now does its job.

---

## 7. Variation test

**Variable changed:** Action from Pass to Block.
**Result:** Scan before: 53, 80, 443 open. Scan after: 53 open, 80 and 443 filtered. Remaining check: GUI reachable from the WORKSTATIONS VLAN.

---

## 8. Tags

`#nmap` `#firewall-rule-field-semantics` `#floating-rules` `#rule-order` `#management-plane-exposure` `#verify-with-a-scan` `#segmentation`
