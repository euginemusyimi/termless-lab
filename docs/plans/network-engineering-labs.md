# Plan: network engineering labs

Ten network labs I want to build on top of what already runs: four VLANs, OPNsense rules, WireGuard, OpenVPN and NetBird. I choose free tools so every lab can be repeated at home. I decide the design first and the tools after: see the [design rationale](../design-rationale.md).

| # | Lab | What I already have | Tools and plan | Status |
|---|---|---|---|---|
| 1 | Enterprise network design | VLANs 10/20/30/40, Kea DHCP, DNS, inter-VLAN rules for three VLANs | Finish MGMT rules and the open NTP checks ([debrief](../debriefs/debrief-ntp-floating-rule-order.md)); isolate MGMT; add voice, guest and IoT VLANs; add a second OPNsense with CARP and pfsync for gateway redundancy. Switch-level practice (HSRP, STP, port security) is in the [campus simulation](campus-simulation.md) | 🟡 |
| 2 | OSPF with several areas | none | First single-area OSPF in the [campus simulation](campus-simulation.md); then FRRouting on small Linux VMs, or the OPNsense `os-frr` plugin; VyOS as a second router | 🔲 |
| 3 | BGP (eBGP, iBGP, route filters) | none | FRR or VyOS with private ASNs; no ISP needed | 🔲 |
| 4 | Site-to-site IPsec | none | IPsec between `vmbr1` and a new `vmbr2` branch network, cloud peer later | 🔲 |
| 5 | Network automation with Python | Git | Python against the OPNsense API (config backup), `proxmoxer` for Proxmox, Netmiko against FRR/VyOS, an Ansible play | 🔲 |
| 6 | Zero trust | segmentation, AD identity, NetBird policies | Add Conditional Access, RADIUS with NPS, device posture in NetBird; write down the gaps (no hardware NAC) | 🟡 |
| 7 | SD-WAN concepts | none | Two WAN links with an OPNsense gateway group (failover and weighting) | 🔲 |
| 8 | Monitoring and observability | none | Zabbix or LibreNMS, Prometheus, Grafana, NetFlow from OPNsense | 🔲 |
| 9 | Data-centre fabric | none | Containerlab with FRR for a spine-leaf VXLAN/EVPN lab | 🔲 |
| 10 | Cloud networking | WireGuard and NetBird experience | A small cloud network with an IPsec/BGP link to the lab; torn down after each session | 🔲 |

## Skills these labs are meant to show

| Skill | Evidence today | Evidence I will add |
|---|---|---|
| Troubleshooting | eleven [debriefs](../debriefs/index.md) and a [gateway runbook](../runbooks/gateway-unreachable.md) | OSPF, HSRP and BGP break-fix write-ups |
| Systems thinking | VLAN design on the [as-built](../as-built.md) page | gateway redundancy, second site |
| Security | firewall rule review, GUI exposure fix | Conditional Access, an AD assessment report |
| Automation | none yet | a Python backup script, an Ansible play |
| Cloud and hybrid | NetBird design | Entra sync, site-to-site VPN to the cloud |
| Communication | debrief sections written for a junior colleague | runbooks and a one-page network overview |

## Order I plan to follow

1. Finish the open hardening items (NetBird peer login expiry and cleanup of an old phone peer (see the [time debrief](../debriefs/debrief-ntp-floating-rule-order.md)), MGMT logging, WAN cleanup, NetBird routing peer).
2. Active Directory structure and the file server.
3. Monitoring and Wireshark.
4. Microsoft cloud tenant.
5. OSPF, then BGP, then the CARP gateway pair.
6. Python and Ansible.
7. Second site with IPsec, then the cloud link.

## How I use AI in the lab

I use an AI assistant to draft commands and explanations, and I verify them against vendor documentation. Each debrief now has a line for what the assistant got wrong or what had gone stale, such as the NetBird *Routes* page that became *Networks*. I do not paste secrets, setup keys or firewall configuration exports into any assistant.

## Related

- Two-site network, break-and-fix, DNS drills and automatic firewall backups: [network projects](network-projects.md).
- Operations side of these labs (NetBox, device login control, reports, lifecycle, load balancing, fabric sizing): [network operations](network-operations.md).
- A fuller target design (zones, flow matrix, build phases) that extends item 1: [enterprise architecture plan](enterprise-architecture.md).
