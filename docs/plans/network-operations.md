# Plan: running the network, not only building it

My lab builds networks well enough. What it does not yet show is the work that keeps one running: knowing what exists, controlling who can log in to devices, reporting on capacity and availability, tracking when equipment goes out of support, changing things safely and rolling back. This page adds that, plus a few switching, load-balancing and fabric exercises that the other plans leave out. Nothing here replaces an earlier plan.

Status: 🔲 planned unless stated. Two scripts are built and tested on made-up data only ([`net_report.py`](../scripts/network/net_report.py) and [`lifecycle_check.py`](../scripts/network/lifecycle_check.py)); I have not run either on real polling data or my real register yet.

| # | Area | Already in the lab | New in this plan | Status |
|---|---|---|---|---|
| 1 | Source of truth for addresses and devices | Hosts table in the [as-built record](../as-built.md); NetBox named in [service management](service-management.md) | A running NetBox with my VLANs, prefixes, devices, rack and cables, feeding an Ansible inventory | 🔲 |
| 2 | Who may log in to a device | AD accounts; RADIUS with NPS listed in [lab 6](network-engineering-labs.md) | RADIUS for 802.1X, TACACS+ for device login with accounting | 🔲 |
| 3 | Switch security and traffic | Port security, DHCP snooping, HSRP, OSPF in the [campus simulation](campus-simulation.md) | EIGRP, ARP inspection, storm control, 802.1X, QoS, multicast | 🔲 |
| 4 | Load balancing | Reverse proxy planned in the [platform plan](platform-skills.md) | Two backends behind a balancer pair, with health checks and a failover test | 🔲 |
| 5 | Data-centre fabric | Containerlab spine-leaf as [lab 9](network-engineering-labs.md) | A sized design, tests and planted faults for that lab | 🔲 |
| 6 | Cloud connectivity | Budget guard and network design in [Azure operations](azure-security-operations.md) | A hub-and-spoke design with a VPN and BGP link; ExpressRoute on paper only | 🔲 |
| 7 | Capacity, performance and availability reports | none | `net_report.py` | 🟡 tool built and tested; no real data yet |
| 8 | Equipment and licence lifecycle | An open item to rearm or rebuild `DC01` | `lifecycle_check.py` and a register | 🟡 tool built and tested; register not started |
| 9 | Change, upgrade and rollback | [Change record template](../reference/change-record-template.md); firewall config backup tool | A timed upgrade with a snapshot, a backup and a rollback | 🔲 |
| 10 | Physical work and wireless | One layer-1 fault ([NO-CARRIER draft](../debriefs/debrief-no-carrier-cable-fault.md)) | An honest list of what I cannot do at home yet | n/a |
| 11 | Specifying, comparing and planning | none | One written specification and option comparison; one project plan | 🔲 |

## 1. One source of truth: NetBox

NetBox is a free, open-source tool for IP address management and data-centre infrastructure documentation, with REST and GraphQL interfaces. I would run its community edition on a small VM in SERVERS with a Kea reservation.

1. Load the four VLANs and their prefixes, then the Proxmox host, the VMs and the firewall as devices and virtual machines. Model the physical host in a rack, with its cables, so the cable record means something.
2. Export the VMs and their addresses as an Ansible inventory, and run a harmless `ansible -m ping` against it.
3. Test: change one VM's address on purpose and see how long the NetBox record stays wrong. Then decide which side is updated first and write the rule down.

A commercial address-and-DNS appliance is not something I can run at home. My equivalent is Kea for DHCP, Unbound and AD DNS for names, and NetBox for the record.

## 2. Who may log in: RADIUS and TACACS+

- **RADIUS.** Use Network Policy Server on `DC01` (already in lab 6) or FreeRADIUS. A switch port in the campus simulation authenticates a client with 802.1X against it.
- **TACACS+.** A separate service for device login, with per-command authorisation and accounting. I will check the current open-source options when I build it; I have not verified one yet.
- **Tests and planted faults:** a wrong shared secret (reject or silence, and what each looks like in the logs); the server unreachable (does the switch fall back to a local account, and is that what I want); an accounting record that shows who ran which command.

## 3. More switch exercises (drafts, not run)

The full table is appended to the [campus simulation](campus-simulation.md#more-exercises-drafts-not-run). In short: a second routing protocol (EIGRP) and redistribution with OSPF; Dynamic ARP Inspection, which uses the DHCP snooping table I already build; storm control; 802.1X with RADIUS; marking and policing traffic (QoS) and measuring it under load; IGMP snooping and PIM sparse mode for multicast.

## 4. Load balancing

Two small web backends behind HAProxy, with a second HAProxy and keepalived (VRRP) for the balancer itself.

1. Health checks on the backends; stop one and watch traffic move.
2. Stop the active balancer and time the failover with a continuous request loop.
3. Plant a fault: a health check that tests the wrong port, so a dead backend stays in the pool.

Commercial balancers use the same ideas under other names (a virtual server, a pool, a health monitor), so the write-up uses those words as well. I have not checked whether a free trial of a commercial balancer is available, so that part stays a gap.

## 5. Data-centre fabric

This extends [lab 9](network-engineering-labs.md). I read three things about it:

- Containerlab runs containerised network operating systems, including Nokia SR Linux and Arista cEOS, and can run FRRouting as a plain container. The Arista image has to be imported separately, as one author of an EVPN series notes.
- The netlab tool can configure EVPN on FRR, SR Linux, cEOS and others.
- A 2021 Nokia talk said an eight-node Clos fits in a VM with 2 vCPUs and 8 GB. That is a vendor claim from five years ago. My Proxmox host shows 40 CPUs and about 172 GB of RAM, so size is not the constraint.

Design: two spines, four leaves, a routed underlay, EVPN-VXLAN overlay, four test hosts. Tests: two hosts on different leaves share a Layer 2 segment; take a spine down and time reconvergence. Planted fault: a wrong route target, so a MAC address is never advertised.

Older data-centre terms map to newer ones: a virtual port channel pair maps to multi-chassis link aggregation (or EVPN multihoming), and FabricPath maps to EVPN-VXLAN. Application-centric fabrics, hypervisor network virtualisation (VMware's NSX, which dropped the "-T" from its name with its 4.0 release) and Fibre Channel over Ethernet are, as far as I have found, not available to run free at home. They stay as reading notes, not labs, until I find otherwise.

## 6. Cloud connectivity

Design on paper first, from Microsoft's networking guidance in the Cloud Adoption Framework:

- A hub virtual network holds the gateway; spoke virtual networks are peered to it (hub-and-spoke).
- A site-to-site VPN gateway connects the lab; ExpressRoute needs a provider circuit, so it is design only for me.
- The same page says ExpressRoute and VPN gateways can coexist, but not on the Basic gateway SKU, and recommends zone-redundant gateways because the older non-zone VpnGw1 to 5 SKUs are being retired. I will confirm the current SKU names on the day I deploy.

Practice: one hub, one spoke, an IPsec link from OPNsense with BGP, then delete the resource group the same day. The budget alert and tags come first, as in the [Azure plan](azure-security-operations.md). I will not state a price until I read it on the day.

## 7. Reports and lifecycle (built)

**`net_report.py`** reads a CSV of polled samples and prints a Markdown table per interface: average and 95th-percentile utilisation (the busier direction), peak, and availability. It flags an interface when its 95th percentile reaches 70% or its availability is below 99.5%. Both thresholds are my own working values. Exit code 2 means something is flagged.

```
python3 net_report.py samples/interface-samples.sample.csv
```

On the made-up sample it flags a busy firewall port and a tunnel that was down half the time.

**`lifecycle_check.py`** reads a register of equipment, software and licences with end-of-sale and end-of-support dates and prints EXPIRED, SOON, NOSALE, UNKNOWN or OK. It does not know vendor dates; I type them in and name the vendor notice in the notes column.

One real item for the first register: my notes say `DC01`'s evaluation licence had about 89 days left on 19 Oct 2026, which puts it around 16 Jan 2027. That is my own arithmetic on an old reading. I check it with `slmgr /dlv` and decide between rearm and rebuild, which is already an open item in the [as-built record](../as-built.md).

Both scripts have unit tests (`test_ops_tools.py`, 9 tests) on made-up data. The next step is feeding `net_report.py` from LibreNMS, Prometheus or a Proxmox export and reading the result for a month.

## 8. Change, upgrade and rollback

1. Pick a change window and write it in a [change record](../reference/change-record-template.md) with the rollback.
2. Snapshot the firewall VM, download a config backup (kept out of the repository), upgrade OPNsense, test, and time each stage.
3. Plant a failed change: restore an older configuration and measure how long it takes to find and reverse. The write-up says it was planted.
4. A one-page on-call note: what would wake me, the first three checks, who I tell.

## 9. What I cannot do at home yet

- **Wireless controllers and access points.** My lab lists no controller or access point. A paper design and a RADIUS-backed WPA2/WPA3 Enterprise plan is all I can write until I have an access point.
- **Racking, stacking and cabling real switches.** The lab is one host. NetBox lets me document a rack and cables, and the NO-CARRIER fault is my layer-1 experience so far.
- **Vendor appliances and controllers.** Network access control, next-generation firewalls and campus controllers are not something I can run free. Catalyst Center (the new name for DNA Center) replaced Prime Infrastructure, whose end-of-life Cisco announced on 31 March 2023, so reading its documentation is the substitute.

## 10. Specifying, comparing and planning

- **Specification and comparison.** Write a one-page requirement for a small branch firewall, compare three options in a table against it, and record the choice and why.
- **Project plan.** A one-page charter and a risk, assumption, issue and dependency list for the branch site in [network projects](network-projects.md).

## Order

Behind the work already in flight (the log collector and its firewall rule), I will build NetBox first, because the inventory, the report and the cloud design all want it. Then the two scripts on real data, RADIUS, the campus extras, load balancing, the fabric, the cloud link, and the change and rollback exercise last. Each planted fault gets a six-question [write-up](../reference/evidence-writeup.md).

## Related

- Where the earlier lab list and the simulation live: [network engineering labs](network-engineering-labs.md), [campus simulation](campus-simulation.md), [network projects](network-projects.md).
- Records, tickets and change control: [service management](service-management.md) and [control evidence](control-evidence.md).
- Cloud side: [Azure operations](azure-security-operations.md).
- Log collector this work follows: [security drills](security-drills.md).
- Management zone, bastion and NetBox in the wider target layout: [enterprise architecture plan](enterprise-architecture.md).
