# Plan: taking the lab closer to a real enterprise design

The lab today is one Proxmox host, one OPNsense firewall and four VLANs. That is a good start and it works, but a large organisation's network has more layers: paired firewalls, a separate management network, two of every core service, a place for guests and backups, monitoring, and a written way to change and recover things. This plan adds those layers **on top of** what is already built. Nothing existing is removed or renamed.

Status: 🔲 planned unless a row says otherwise. Nothing on this page has been built yet.

## What a one-host lab can and cannot copy

I can copy the **design**: roles, zones, redundancy between virtual machines, and the procedures. I cannot copy **scale or hardware**: there are no separate physical switches, no second site, no real ISP pair. Two firewall VMs on one Proxmox host protect against a failed VM or a bad upgrade, not against the host dying. I say that wherever it matters, so the lab is not credited with resilience it does not have.

## Today

This is the diagram of the lab as it stands (the as-built record has the details):

```mermaid
flowchart LR
    ISP[Internet] --> WAN[Proxmox vmbr0<br/>WAN bridge]
    WAN --> FW[OPNsense VM<br/>firewall, DHCP, NTP]
    FW --> TRUNK[vmbr1<br/>VLAN trunk]
    TRUNK --> MGMT[MGMT VLAN]
    TRUNK --> SRV[SERVERS VLAN<br/>domain controller,<br/>NetBird routing peer]
    TRUNK --> WS[WORKSTATIONS VLAN<br/>domain-joined client]
    TRUNK --> DMZ[DMZ VLAN]
    FW -. remote access .-> NB[NetBird peers]
```

## Target

```mermaid
flowchart TB
    ISP[Internet] --> WAN[vmbr0<br/>WAN bridge]
    WAN --> FW1[OPNsense primary]
    WAN --> FW2[OPNsense secondary]
    FW1 <-. CARP, pfsync,<br/>config sync .-> FW2
    FW1 --> TRUNK[vmbr1 VLAN trunk]
    FW2 --> TRUNK
    TRUNK --> MGMT[MGMT]
    TRUNK --> SRV[SERVERS<br/>DC01, second DC,<br/>monitoring, NetBird peer]
    TRUNK --> WS[WORKSTATIONS]
    TRUNK --> DMZ[DMZ<br/>reverse proxy]
    TRUNK --> GST[GUEST]
    TRUNK --> BKP[BACKUP]
    TRUNK --> OOB[OOB-MGMT<br/>bastion, syslog, NetBox]
    FW1 -. site-to-site .-> BR[Branch site]
    FW1 -. VPN and BGP .-> AZ[Azure hub and spokes]
    FW1 -. remote access .-> NB[NetBird peers]
```

Text version: the same chain as today, but with two firewalls sharing one gateway address, and three new zones (guest, backup, out-of-band management) next to the existing four, plus the branch and Azure links already planned. I will redraw this in a proper diagramming tool once the first phases are built.

## Layer by layer

| Layer | What a large organisation usually has | The lab today | What I add | Detail in | Status |
|---|---|---|---|---|---|
| Edge firewall | A pair that fail over, with synced state and config | One OPNsense VM | Second OPNsense VM with CARP, pfsync and config sync | [network engineering labs](network-engineering-labs.md) item 1 | 🔲 |
| Perimeter zone | A DMZ with a reverse proxy or web firewall in front of servers | Empty DMZ with a Debian test VM | A reverse proxy in the DMZ that is the only way in to any published service | [network operations](network-operations.md) | 🔲 |
| Zones and rules | Named zones, default deny between them, written flow matrix | Four VLANs with rules built and tested one by one | A written flow matrix (below) and the missing zones | [as-built](../as-built.md), [network projects](network-projects.md) | 🟡 |
| Core, distribution, access | Layered switching with spanning tree and first-hop redundancy | None on real switches | Simulated in the campus lab | [campus simulation](campus-simulation.md) | 🔲 |
| Hypervisor layer | A cluster of at least three hosts, shared or replicated storage | One host | Optional nested Proxmox nodes to learn quorum and HA | below | 🔲 |
| Identity | At least two domain controllers, sites, an internal certificate authority, 802.1X | One DC, domain-joined client | Second DC, AD sites, certificate services, RADIUS for 802.1X | [small-business identity](small-business-identity.md), [network operations](network-operations.md) | 🔲 |
| Core services | Redundant DNS, DHCP and time | Kea DHCP and DNS running; NTP verified | Second DNS, Kea in hot-standby, a time hierarchy | [NTP write-up](../writeups/ntp-clock-skew.md) | 🟡 |
| Management plane | A separate management network, a jump host, central logging, a source of truth | MGMT VLAN | A separate OOB-MGMT zone, a bastion host, syslog, NetBox | [network operations](network-operations.md) | 🔲 |
| Monitoring | SIEM, intrusion detection, flow data, alert routing | Wazuh VM created, install pending | Wazuh, then Suricata, then flow export | [security drills](security-drills.md), [detection and analysis](detection-and-analysis.md) | 🟡 |
| Backup and recovery | Backups stored apart from production with tested restores and stated recovery targets | Config exports taken by hand | A BACKUP zone, scheduled backups, a timed restore test | [cloud, backup and security tools](cloud-backup-and-security-tools.md) | 🔲 |
| Guest and IoT | Separate, internet-only networks | None | GUEST zone, internet only | [network engineering labs](network-engineering-labs.md) | 🔲 |
| Remote access | MFA-backed VPN or zero-trust access, logged | NetBird in relay mode | Keep NetBird; add login expiry rules and logging | [as-built](../as-built.md) | 🟡 |
| Branch and cloud | Site-to-site tunnels, dynamic routing, a cloud hub | Planned only | Branch tunnel, then Azure hub and spoke | [network operations](network-operations.md), [Azure security operations](azure-security-operations.md) | 🔲 |
| Change and recovery | Change records, rollback plans, runbooks, drills | Debriefs and one runbook | A change record for each phase below, with a rollback | [service management](service-management.md), [control evidence](control-evidence.md) | 🟡 |

## Flow matrix (target)

Default is deny. A row says what the source zone may start toward each destination. "Existing" means a rule already exists in the as-built record; I confirm each cell against the live rules before I mark it built.

| From \ To | Internet | MGMT | OOB-MGMT | SERVERS | WORKSTATIONS | DMZ | GUEST | BACKUP |
|---|---|---|---|---|---|---|---|---|
| Internet | n/a | no | no | no | no | only published ports to the reverse proxy | no | no |
| MGMT | updates | n/a | no | admin ports | admin ports | admin ports | no | no |
| OOB-MGMT | no | admin ports | n/a | admin ports | no | admin ports | no | admin ports |
| SERVERS | updates, time | no | syslog only | n/a | replies only | no | no | backup ports |
| WORKSTATIONS | web | no | no | directory, DNS, time, monitoring agent | n/a | web | no | no |
| DMZ | no | no | syslog only | one named backend port | no | n/a | no | no |
| GUEST | web only | no | no | no | no | no | n/a | no |
| BACKUP | no | no | no | replies only | no | no | no | n/a |

## Address plan additions

The existing networks keep their addresses and VLAN IDs. The third octet stays equal to the VLAN ID.

| Zone | VLAN | Subnet | Notes |
|---|---|---|---|
| GUEST | 50 | `10.10.50.0/24` | Internet only |
| BACKUP | 90 | `10.10.90.0/24` | Backup traffic only |
| OOB-MGMT | 99 | `10.10.99.0/24` | Bastion, syslog, NetBox |
| Campus simulation, Azure, branch | n/a | `10.60.0.0/16`, `10.70.0.0/16`, `10.80.0.0/16` | Already planned, no overlap |

## Build phases and exit tests

Each phase ends with a check I can observe, and a change record with a rollback written before I start.

| Phase | Work | Exit test |
|---|---|---|
| A. Baseline | Verify the config backup is stored off the host and encrypted; start NetBox with the existing networks | Restore the backup into a test VM and compare |
| B. Firewall pair | Add a PFSYNC-only bridge, a second OPNsense VM, CARP on **one** VLAN first, then the rest | Stop the primary during a ping; count the lost replies and time to recovery |
| C. Second DC | Join a second DC, move DNS and time to it as backup | Stop DC01; clients still sign in and resolve names |
| D. Management plane | Add VLAN 99, a bastion, syslog collection | Admin access only from the bastion; logs from the firewall arrive |
| E. New zones | GUEST and BACKUP with rules from the matrix | A guest VM reaches the internet and nothing internal; a backup restores in a timed test |
| F. Monitoring | Wazuh, then Suricata on the firewall | A planted failed-logon burst and a port scan appear in the dashboards |
| G. Optional | Two nested Proxmox VMs plus a quorum device | One node stopped; the cluster keeps quorum |
| H. Sites | Branch tunnel, then Azure hub | A ping across each tunnel, then a planted tunnel break |

## Facts I checked, and one decision for me

- OPNsense high availability is built from CARP, pfsync and XMLRPC config sync, as its own [CARP how-to](https://docs.opnsense.org/manual/how-tos/carp.html) describes. [Its high-availability page](https://docs.opnsense.org/manual/hacarp.html) says both nodes need the same version so state sync works. A dedicated sync interface is the usual recommendation.
- Kea can run in hot-standby on OPNsense, but community reports describe conflicts and race conditions, so I treat it as something to test, not to assume.
- Proxmox says high availability needs at least three nodes for reliable quorum ([Proxmox cluster manager](https://pve.proxmox.com/wiki/Cluster_Manager)). A two-node cluster needs a third vote from a quorum device.
- **Decision for me before phase B:** CARP gives every subnet a shared gateway address and gives each firewall its own address. My clients use the `.1` address today, so the shared address takes `.1` and the two firewalls move to other addresses. That changes existing interface addresses. I will do it on one test VLAN first, with a config backup and written rollback.
- Not checked: whether nested virtualisation is enabled on this host; how the home router's port forwarding behaves with a shared WAN address.

## Limits I will state in every write-up

One host is one point of failure. Firewall failover here proves the procedure, not hardware resilience. Recovery time and recovery point targets I set are my own working numbers, not commitments to anyone.

## Planned breaks to write up

Each is planted on purpose and the write-up says so, in the [six-question format](../reference/evidence-writeup.md): stop the primary firewall mid-session; mismatched CARP group IDs on the two nodes; block the sync interface and watch config drift; stop the first DC; break DNS on the second DC; restore a backup that has a corrupt file.

## Related

- Firewall pair and extra VLANs: [network engineering labs](network-engineering-labs.md). Switching and 802.1X practice: [campus simulation](campus-simulation.md).
- Second DC, certificate services and RADIUS: [small-business identity](small-business-identity.md).
- NetBox, bastion, change records and the project plan: [network operations](network-operations.md) and [service management](service-management.md).
- Wazuh, Suricata and the drills the zones feed: [security drills](security-drills.md) and [detection and analysis](detection-and-analysis.md).
- Backups with a tested restore: [cloud, backup and security tools](cloud-backup-and-security-tools.md).
- Cloud hub and spoke: [Azure security operations](azure-security-operations.md).
- Rule evidence and the current build: [control evidence](control-evidence.md), [network projects](network-projects.md) and the [as-built record](../as-built.md).
- Where AI agents would sit in this layout: [securing AI systems](ai-security.md).
