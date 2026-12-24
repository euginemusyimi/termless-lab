# Runbook: a host cannot reach its default gateway

I work from the bottom layer up and stop at the first layer that fails. Most of my own incidents were in the first three layers, which is why those rows link to a debrief.

**Before anything else:** confirm which machine you are typing on (`ip -br a` on Linux, `ipconfig` on Windows). I once tested "from SERVERS" on a machine that was really on WORKSTATIONS, and pinging your own address proves nothing ([servers debrief](../debriefs/debrief-servers-segmentation.md)).

| # | Layer and question | Lab A (Proxmox, OPNsense, Windows, Linux) | Lab B (Cisco, simulator) | My debrief |
|---|---|---|---|---|
| 1 | **Addressing.** Does the host have the right IP, mask and gateway? A `169.254.x.x` address means no DHCP answer | `ipconfig /all`; `ip -br a` and `ip r`; Services → Kea DHCP on OPNsense | `show ip dhcp binding` on the DHCP server | [Kea](../debriefs/debrief-dnsmasq-kea-port-conflict.md), [netplan](../debriefs/debrief-netplan-networkmanager-renderer.md) |
| 2 | **Link.** Is the interface up? | `ip link` (look for `NO-CARRIER`); Proxmox VM → Hardware → network device (check the Disconnect box is off) | `show interfaces fa0/10 status`. If `err-disabled`, find out why first (`show port-security interface fa0/10`), then `shutdown` and `no shutdown` | [NO-CARRIER](../debriefs/debrief-no-carrier-cable-fault.md) |
| 3 | **VLAN.** Is the port or virtual NIC in the right VLAN? | Proxmox → VM → Hardware → network device → VLAN tag; after a change, do a full Stop and Start | `show vlan brief`; `show mac address-table interface fa0/10`; `show interfaces trunk` (is the VLAN allowed?); `show spanning-tree interface fa0/10` (PortFast, forwarding) | [VLAN tag recurrence](../debriefs/debrief-vlan-tag-recurrence.md) |
| 4 | **Gateway reachable.** Does the host resolve the gateway's MAC, and does it answer? | `arp -a` or `ip neigh` (an incomplete or FAILED entry means no reply); `ping <gateway>`; OPNsense Interfaces → Diagnostics → ARP Table | `show ip arp` on the L3 switch; with HSRP, ping the physical address and the virtual address separately; the virtual MAC starts `0000.0c07.ac` and ends in the group number in hex (group 110 is `ac6e`) | |
| 5 | **Beyond the gateway.** Can it reach other networks? | `traceroute` / `tracert`; check the interface rules on OPNsense | `show ip route`; `show ip ospf neighbor` | [DMZ](../debriefs/debrief-dmz-segmentation.md) |
| 6 | **Policy.** Is a rule blocking it? | Firewall → Log Files → Live View, filter by source and port, click `i` to see the rule. Floating rules match before interface rules and the first match wins | `show access-lists`; `show ip interface vlan 110 \| include access list` | [Workstations](../debriefs/debrief-workstation-segmentation.md), [GUI exposure](../debriefs/debrief-opnsense-gui-exposure.md) |

## Things I got wrong before, so I check them

- A ping that fails may be my own rule, not a fault. I allow ping to the gateway explicitly, and I once had a destination of `any` where I meant one host, so a test passed that should have failed.
- If the gateway's physical address answers but the virtual address does not, suspect the redundancy protocol (HSRP, VRRP or CARP), not the host.
- Missing `preempt` does not make a gateway flap. It only means a recovered higher-priority router does not take the active role back. Flapping points to lost hellos or a layer 2 problem.
- The MAC address table holds MAC addresses and VLANs, not IP addresses. Use `show ip arp` to join an IP to a MAC.
- Defaults for HSRP are a 3-second hello and a 10-second hold time, so failover takes about 10 seconds until I tune the timers.

*The Lab B column is from my plan and I have not run it yet.*
