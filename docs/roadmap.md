# Roadmap

What I have built, what I am working on, and what I plan to build next. Status as of 1 Nov 2026. Detailed plans: [small-business identity](plans/small-business-identity.md), [network engineering labs](plans/network-engineering-labs.md) and [campus simulation](plans/campus-simulation.md) and [Linux administration](plans/linux-rhcsa-track.md), [endpoint management](plans/endpoint-management-mdm.md), [cloud and security tools](plans/cloud-backup-and-security-tools.md) and [service management](plans/service-management.md). Why the lab is designed this way: [design rationale](design-rationale.md).

Legend: ✅ built · 🟡 in progress · 🔲 planned

## Built

| Area | What I built |
|---|---|
| Hypervisor | Proxmox VE with `vmbr0` (WAN) and a VLAN-aware `vmbr1` trunk |
| Firewall | OPNsense VM with VLANs 10/20/30/40, Kea DHCP, Unbound DNS, aliases and rules |
| Identity | Windows Server 2025 domain controller (`TermlessSolution.local`), `HQ` OU, a domain-joined client, Default Domain Policy |
| Troubleshooting | Eleven written debriefs, see [Debriefs](debriefs/index.md), and a layered [gateway-unreachable runbook](runbooks/gateway-unreachable.md) (the Cisco column is drafted, not run) |
| Evidence write-ups | Six-question short write-ups (two written, [index](writeups/index.md)), an eight-field record and a CI check; format on the [evidence write-up page](reference/evidence-writeup.md). Queue: OPNsense rebuild after a kernel panic, the NO-CARRIER draft, and planted breaks for AD, VPN, backup, monitoring and hybrid identity |
| Network operations | A [plan](plans/network-operations.md) for NetBox, device login control, load balancing, fabric sizing, cloud connectivity and change/rollback, plus two built tools (capacity and availability report, lifecycle check) tested on made-up data only |
| AI security | A [plan](plans/ai-security.md) for prompt-injection tests on my own model, MCP tool checks, agent tokens, model-file gates, RAG access control, a fuzz gate and model cards, plus ten small tested tools (made-up data only) | 🔲 planned, tools built |
| Enterprise architecture | A [plan](plans/enterprise-architecture.md) adding a firewall pair, management and guest zones, backup zone, second DC and monitoring on top of what exists, with build phases and exit tests | 🔲 planned |

## In progress

| Item | Status | Next step |
|---|---|---|
| Segmentation hardening | 🟡 | GUI rule fixed and proven with Nmap on 24 Oct ([debrief](debriefs/debrief-opnsense-gui-exposure.md)); next, repeat the scan from VLAN 30 and review rules on every VLAN |
| Remote access with NetBird | 🟡 | Add the routing peer, enable IP forwarding, test from a laptop on another network, tighten the policy |
| Inter-VLAN firewall rules | 🟡 | WORKSTATIONS, SERVERS and DMZ done ([workstations](debriefs/debrief-workstation-segmentation.md), [servers](debriefs/debrief-servers-segmentation.md), [dmz](debriefs/debrief-dmz-segmentation.md)); next MGMT logging and isolation, WAN cleanup, and the open checks from the [NTP debrief](debriefs/debrief-ntp-floating-rule-order.md) (WORKSTATIONS and SERVERS NTP now work; DMZ and MGMT rules were corrected but not re-tested). Pattern: DNS to the firewall, workstations to the domain controller only on AD ports, GUI only from an admin host, logging on blocks. Snapshot the OPNsense VM and export its config first |
| Group Policy | ✅ | Client moved into `HQ`; `GPO-OpenVPN-Deploy` applied and OpenVPN Connect installed (verified with `gpresult`). Drive-mapping preference still to build |
| OpenVPN on OPNsense | 🟡 | Certificates created (server and client); export and test still to do |

## Planned labs

| Lab | Why I want to do it |
|---|---|
| OPNsense config export and restore onto a fresh VM | Prove I can recover the firewall |
| Proxmox Backup Server and a timed VM restore | Know my real restore time |
| Wireshark on the domain client (DHCP, DNS, Kerberos) | See the protocols behind the problems I debugged |
| Rule review on every VLAN with screenshots | Document the full rule set |
| Second site (`vmbr2`) with a branch firewall and site-to-site VPN | Practise two-site networking inside the lab |
| Extra VLANs (voice, guest, IoT) with rules between them | Practise segmentation beyond the first four VLANs |
| Monitoring (LibreNMS or Zabbix, Uptime Kuma) | Detect faults like a drifted VLAN tag automatically |
| Log collection (Wazuh or Splunk) | Practise detection on my own lab logs |
| Professional AD build: OUs, 40 sample users, AGDLP groups, delegation, LAPS, file server, second DC | Make the directory look and behave like a small company's |
| Microsoft 365 tenant: Entra sync, Exchange, Intune, Autopilot, dynamic groups, conditional access ([plan](plans/endpoint-management-mdm.md)) | Learn cloud identity and device management alongside AD |
| AWS VM, snapshot and AWS Backup restore, VPC security, Wazuh and a prepared endpoint-security trial ([plan](plans/cloud-backup-and-security-tools.md)) | Practise cloud backup and security tooling on a budget |
| Azure network, VM, Entra identities, logging and Microsoft Sentinel, with an incident report ([plan](plans/azure-security-operations.md)) | Practise cloud network security, logging and detection end to end |
| Five security drills: AD and DNS fault, Kerberos clock skew, central logging with Wazuh, Greenbone scan and re-scan, EICAR detection incident ([plan](plans/security-drills.md)) | Practise detection and response on the lab I already run |
| AI tools with rules: API cost and keys, a read-only MCP server, least-privilege tokens, local and cloud models ([plan](plans/ai-in-the-lab.md)) | Use AI on the lab without leaking secrets or giving it admin access |
| Endpoint protection, device management and a self-hosted password manager, tied together in one lost-laptop exercise ([plan](plans/endpoint-defence-stack.md)) | Show detect, contain and recover working on one device |
| Eight security controls (access, cloud config, logging, encryption, patching, change, recovery, data handling), each with a test and evidence ([plan](plans/control-evidence.md)) | Prove controls work instead of only stating them |
| Six network projects: a branch site with a tunnel, break-and-fix practice, DNS drills, packet-capture analysis, end-to-end packet tracing and automatic firewall configuration backups ([plan](plans/network-projects.md)) | Practise two-site networking, troubleshooting method and network automation |
| Detection and analysis: Suricata, Zeek, indicator handling, built-in tool abuse, impossible travel, phishing and look-alike domains, baseline drift and response metrics, with eight tested helper scripts ([plan](plans/detection-and-analysis.md)) | Practise spotting and investigating malicious activity end to end |
| Risk-based fixing with exploit-likelihood and known-exploited data, software bills of materials, a guarded response-automation script, extended detection and cloud-and-hybrid monitoring mapped to my lab, and rules for using AI in security work ([plan](plans/risk-supply-chain-automation-ai.md)) | Decide what to fix first, know what is inside the software, and use AI without trusting it blindly |
| Python log triage, checks on every commit, a load balancer, hardened containers, web application testing with Burp and ZAP, OpenTofu, scheduled jobs, RAID practice and a database restore ([plan](plans/platform-skills.md)) | Fill the remaining gaps in automation, web security and storage |
| Ticket and change records for lab work, using ITIL practices ([plan](plans/service-management.md)) | Run the lab like a service, not just a project |
| Campus simulation in Packet Tracer: HSRP, OSPF, STP, EtherChannel, port security, DHCP snooping ([plan](plans/campus-simulation.md)) | Practise switching and first-hop redundancy that my real lab cannot show |
| Linux administration practice for the RHCSA objectives: storage, SELinux, firewalld, chrony, boot recovery ([plan](plans/linux-rhcsa-track.md)) | Get hands-on with Red Hat's tooling alongside my Ubuntu experience |
| Routing labs: OSPF and BGP with FRR, CARP gateway pair | Cover routing beyond static routes |
| Python and Ansible automation against OPNsense and Proxmox | Replace repeated manual steps |
| Site-to-site IPsec to `vmbr2`, then a small cloud network | Practise hybrid connectivity on a budget |
| Windows Server patching and DC rearm/rebuild before the evaluation expires | Keep the lab healthy |

## Certifications I am considering

I already hold CCNA, CySA+ and AZ-104. The labs above are how I practise what those exams cover. Next candidates are RHCSA (the RHEL 10 version) and Microsoft identity or Microsoft 365 exams, chosen after the labs so the study has hands-on context.

## Debriefs still to write

- OPNsense reinstall after a kernel panic
- Oracle Cloud capacity and region-quota blockers
- OpenVPN certificate and export errors
- GPO scope: computer in the default Computers container
