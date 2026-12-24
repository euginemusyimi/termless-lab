# Lab Task Debriefs

Each debrief records one real task or incident: what I did, what broke, the root cause, what I would change, and a plain-language explanation. They feed the [Concept Map](../concept-map.md). Template: [debrief template](../reference/debrief-template.md).

| Debrief | Topic |
|---|---|
| [dnsmasq / Kea port conflict](debrief-dnsmasq-kea-port-conflict.md) | Two services fighting for DHCP port 67 |
| [WireGuard blocked by ISP](debrief-wireguard-isp-blocking.md) | Inbound VPN traffic blocked upstream |
| [VLAN tag mismatch (recurring)](debrief-vlan-tag-recurrence.md) | Proxmox NIC tag vs. intended VLAN |
| [netplan / NetworkManager renderer](debrief-netplan-networkmanager-renderer.md) | Static IP silently not applied |
| [NetBird remote access](debrief-netbird-remote-access.md) | Mesh VPN with a routing peer |
| [OPNsense GUI exposure](debrief-opnsense-gui-exposure.md) | Block rule was actually a Pass rule |
| [WORKSTATIONS segmentation](debrief-workstation-segmentation.md) | A ping rule with destination `any` defeated the block rule |
| [SERVERS segmentation](debrief-servers-segmentation.md) | Testing from the wrong VM looked like a rule failure |
| [DMZ segmentation](debrief-dmz-segmentation.md) | Testing with the shell alone on a minimal VM |
| [Time for the domain controller](debrief-ntp-floating-rule-order.md) | A Floating block above my NTP pass rules; clock skew and Kerberos |
| [NO-CARRIER cable fault (draft)](debrief-no-carrier-cable-fault.md) | Host lost its uplink at layer 1 |

Each debrief is the long version. Short, fifteen-minute versions of the same failures are in [short write-ups](../writeups/index.md); the format is on the [evidence write-up page](../reference/evidence-writeup.md).
