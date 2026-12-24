# Design rationale

Why the lab is built the way it is. I wrote the requirements first and chose the design to fit them, so each decision below has a reason and a trade-off. Where the design is weak, I say so.

## Requirements and constraints

| Requirement | Why |
|---|---|
| Practise network segmentation and firewall policy | The skill I most want evidence for |
| A Windows domain with real policy | Most small offices run one |
| Remote access with **no inbound ports** | My ISP blocks inbound traffic ([WireGuard debrief](debriefs/debrief-wireguard-isp-blocking.md)) |
| Everything recoverable and documented | Each change gets an as-built update and, when something breaks, a debrief |

Constraints: one Proxmox host, no physical managed switch, and no client data or production systems in the lab.

## Layers: how my lab maps to a campus design

| Campus layer | Job | In my lab |
|---|---|---|
| Core and distribution (collapsed into one) | Routing between networks, policy, upstream link | The OPNsense VM: inter-VLAN routing, firewall rules, DHCP, DNS |
| Access | Where devices connect, VLAN membership | The Proxmox VLAN-aware bridge `vmbr1` with a VLAN tag on each VM's network card |

I collapsed core and distribution into one device because the lab has one host and under a dozen machines. The cost is a single point of failure. In a production network I would separate the layers and use a redundant pair of gateways. I plan to practise that with a second firewall ([lab plans](plans/network-engineering-labs.md)).

There is no physical switch, so I cannot practise spanning tree, EtherChannel, port security or DHCP snooping on real hardware. I plan to practise those in a simulator ([campus simulation](plans/campus-simulation.md)) and not buy switches first.

## Decisions

| Decision | Why | Trade-off |
|---|---|---|
| VLANs by function and trust: 10 MGMT, 20 SERVERS, 30 WORKSTATIONS, 40 DMZ | Different trust levels need different rules | More rules to write and test |
| VLAN ID is the third octet (VLAN 30 is `10.10.30.0/24`), one `/24` per VLAN | I can read a VLAN from an address and the other way round | Wastes address space; fine inside a lab |
| Allow-lists at the gateway: workstations reach the domain controller only on AD ports, servers cannot start connections to other internal networks, the DMZ reaches the internet only | Limits what a compromised machine can reach | Every new service needs a rule |
| Used Floating rules to override the early allow-all rules | Floating Quick rules are matched first | Harder to read than rules on each interface; I plan to move them |
| NetBird for remote access | Works with outbound connections only | Depends on a hosted control plane; **not yet proven end to end** |
| One domain controller on an evaluation licence | Enough for policy and DNS practice | No redundancy, and the licence expires |
| Logging on block rules | I can prove a rule fired | Noise; for chatty traffic like NTP I plan to enable logging only while testing |

## Where the design is weak today

- MGMT is still allow-all. A management network should be the most restricted, not the least. Next step: log it, then limit it to the admin host and the services it needs, with no direct internet access.
- One firewall and one domain controller, no tested restore.
- No monitoring, so a drifted VLAN tag is found by a person, not an alert ([VLAN tag debrief](debriefs/debrief-vlan-tag-recurrence.md)).
- No guest, IoT or voice VLANs yet.

## What I would do differently in production

Separate core, distribution and access. Use redundant gateways (HSRP or VRRP on switches, CARP on firewalls), spanning tree aligned with the active gateway, routed links between layers, and a dedicated management network with its own access rules. The simulated campus is where I practise these.
