# Lab Task Debrief — Restricting the DMZ VLAN (and testing without the usual tools)

## 0. Task identifier

**Date:** 2026-11-01
**Task/lab name:** Make VLAN 40 internet-only: DNS and ping to its own gateway, no firewall GUI, no other VLANs
**Related project:** Termless Lab inter-VLAN segmentation (follows the WORKSTATIONS and SERVERS debriefs)
**Time spent:** (fill in)

---

## 1. What was I trying to do?

Finish the DMZ part of the segmentation. A DMZ host is the machine most likely to be compromised, so it must not be able to reach the domain controller, the admin VLAN or the firewall's web GUI.

---

## 2. What did I actually do?

1. Snapshotted the OPNsense VM and downloaded a config backup.
2. Moved Debian test VM 100 onto VLAN 40 (bridge `vmbr1`, tag 40), with a full stop and start. It received `10.10.40.100`.
3. Added four rules on the DMZ interface: pass DNS to the DMZ gateway address, pass ping to it, block the firewall GUI ports (logged), block everything else to `Internal_Nets` (logged). The existing allow-all rule stays last, so only the internet remains open.
4. Tested from the Debian VM.

```
ping -c3 10.10.40.1                 # gateway: works
ping -c3 8.8.8.8                    # internet: works
nslookup example.com 10.10.40.1     # DNS through the firewall: works
ping -c3 10.10.20.10 / 10.10.30.10 / 10.10.10.1   # DC01, admin VM, MGMT gateway: 100% loss
for p in 53 80 443; do timeout 3 bash -c "echo > /dev/tcp/10.10.40.1/$p" 2>/dev/null && echo "$p open" || echo "$p blocked"; done
```

---

## 3. What broke — on purpose or not?

**Broke on purpose? (Y/N):** N

**What was the failure signature?** Not a rule failure. A fresh Debian install had no `curl` or `nmap`, and my user was not in the sudoers file, so the planned GUI test could not run (`curl: command not found`, `eugine is not in the sudoers file`).

**How did I diagnose it?** I did not need extra packages. Bash can open a TCP connection by itself with `/dev/tcp`, so I tested ports 53, 80 and 443 with a short loop and `timeout`.

**Root cause:** Minimal installs lack the usual test tools, and the first test commands assumed they existed.

**Fix:** Use the shell built-in test. Result: 53 open, 80 and 443 blocked.

### Evidence (screenshots)

![DMZ VM allowed traffic](../images/ubuntu-dns/dmz-vm-tests-allowed.png){ width="760" }
*Figure: the DMZ VM reaches its gateway, the internet and DNS through 10.10.40.1.*

![DMZ VM blocked pings](../images/ubuntu-dns/dmz-vm-pings-blocked.png){ width="760" }
*Figure: pings to DC01, the admin VM and the MGMT gateway show 100% packet loss.*

![GUI port test from the DMZ VM](../images/nmap/dmz-gui-port-test.png){ width="760" }
*Figure: `/dev/tcp` test: DNS (53) open, ports 80 and 443 blocked.*

![Live View showing DMZ blocks](../images/opnsense/live-view-dmz-blocks-2026-11-01.png){ width="760" }
*Figure: Live View filtered on `action contains block`: three DMZ lines labelled "Block DMZ to firewall GUI" (10.10.40.100 to 10.10.40.1:443). The rest is WAN noise from the home network.*

---

## 4. What would I do differently next time?

- Check which test tools exist on a new VM before writing a test plan, or install `curl`, `nmap` and `sudo` right after the OS install.
- Keep the shell-only test (`/dev/tcp`) in my notes for minimal systems.
- Watch Live View for blocked traffic I did not plan for. Here it also showed the admin VM's time sync to its gateway being blocked, which I handle with an explicit NTP rule per VLAN.

---

## 5. Real-world context

Named public incident: **not found yet.**

**Connection:** A DMZ host that can reach internal networks defeats the point of a DMZ. Isolating it from the domain controller and the management plane limits what an attacker gets after compromising it.

---

## 6. Explain it to a junior colleague

A DMZ is a quarantine zone for machines that face risk. The rule set says: you may use the internet and ask the firewall for DNS, but you may not talk to anything inside. I proved it by pinging the inside (no reply) and by trying the firewall's admin page (refused), and the firewall logged each refused attempt with the rule name.

---

## 7. Variation test

**Variable changed:** destination of the test from the internet (allowed) to each internal target (blocked).
**Result:** gateway, internet and DNS work; DC01, the admin VM, the MGMT gateway and the firewall GUI are unreachable. Remaining: an explicit NTP rule so the DMZ VM can sync its clock with its gateway.

---

## 8. Tags

`#segmentation` `#dmz` `#least-privilege` `#bash-dev-tcp` `#logging` `#minimal-install-tools`
