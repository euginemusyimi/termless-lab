# Plan: campus network simulation (Lab B)

My real lab has no physical switches, so I cannot practise spanning tree, EtherChannel, port security, DHCP snooping or first-hop redundancy on it. This simulated campus fills that gap without risking the real lab. Status: 🔲 planned. The configs below are drafts that I have **not run yet**.

## Design

Requirements first: users and servers on separate VLANs, a management VLAN, a gateway that survives the loss of one distribution switch, and routing that does real work.

```
                 EDGE-R1  (simulated internet: 198.51.100.1)
                 /       \
        10.60.0.0/30   10.60.0.4/30        routed links, OSPF area 0
               /           \
        DIST-SW1 ======= DIST-SW2          EtherChannel trunk between them
     (HSRP active,      (HSRP standby,
      STP root)          STP secondary)
               \           /
               ACCESS-SW1  ---  user PC (VLAN 110), server (VLAN 120)
```

| Item | Value |
|---|---|
| Address block | `10.60.0.0/16`, separate from my real lab so the two can be linked later without renumbering |
| VLAN 110 USERS | `10.60.10.0/24`; gateway (HSRP) `.1`, DIST-SW1 `.2`, DIST-SW2 `.3` |
| VLAN 120 SERVERS | `10.60.20.0/24`; same pattern |
| VLAN 199 MANAGEMENT | `10.60.99.0/28` (14 hosts is enough); gateway `.1`, switches `.2`-`.4` |
| Point-to-point links | `10.60.0.0/30` and `10.60.0.4/30` (two usable addresses each) |
| Native VLAN | 999 on every trunk; unused ports sit in 999, shut down |

Why these choices:
- **OSPF carries real routes.** DIST-SW1 and DIST-SW2 both own the user and server subnets, and a connected route always beats an OSPF route. So OSPF between two switches that share the same VLANs would do nothing. EDGE-R1 gives it work: it sends a default route down, and learns the subnets up.
- **STP root matches the HSRP active switch**, so traffic does not cross the inter-switch link to reach the active gateway.
- **Passive interfaces by default**, so a device on a user port can never form an OSPF neighbour.

## Configs (drafts)

- [DIST-SW1](../scripts/campus-sim/DIST-SW1.cfg), [DIST-SW2](../scripts/campus-sim/DIST-SW2.cfg), [ACCESS-SW1](../scripts/campus-sim/ACCESS-SW1.cfg), [EDGE-R1](../scripts/campus-sim/EDGE-R1.cfg)

Tools: Packet Tracer for the full topology (free with a Cisco Networking Academy account). I will check that the chosen device models support HSRP, LACP and DHCP snooping before I build. CML-Free allows five nodes, so I would use a reduced version there (two distribution switches, one access switch, the edge router and one host).

## What "working" looks like

| Check | Expected |
|---|---|
| `show standby brief` on DIST-SW1 | `Active` for groups 110, 120, 199; DIST-SW2 `Standby` |
| `show etherchannel summary` | `Po1(SU)` with both member ports `(P)` |
| `show spanning-tree vlan 110` | DIST-SW1 is the root |
| `show ip ospf neighbor` on EDGE-R1 | Two neighbours in `FULL` |
| `show ip route ospf` on DIST-SW1 | A default route (`O*E2`) learned from EDGE-R1 |
| PC gets an address from DIST-SW1 | `10.60.10.x`, gateway `10.60.10.1` |
| PC pings `198.51.100.1` | Replies, through the HSRP active switch |
| `show ip dhcp snooping binding` | The PC's lease is listed |

## Break-fix exercises

Each becomes a debrief with a variation test.

| Fault | First command to run |
|---|---|
| User port in the wrong VLAN | `show vlan brief` |
| Port-security violation (third MAC on Fa0/10) | `show port-security interface fa0/10` |
| Trunk missing a VLAN | `show interfaces trunk` |
| PortFast missing on an access port | `show spanning-tree interface fa0/10` |
| HSRP priority or preempt wrong | `show standby brief` |
| HSRP failover time: shut DIST-SW1's VLAN 110 interface, measure, then tune the timers | continuous ping |
| EtherChannel mode mismatch | `show etherchannel summary` |
| OSPF wrong wildcard mask or area | `show ip ospf interface brief` |
| OSPF hello or dead timer mismatch | `show ip ospf interface` |
| Passive interface set on the routed link | `show ip protocols` |
| ACL blocking ping | `show access-lists` |
| Rogue DHCP server, with and without snooping | `show ip dhcp snooping binding` |

Later: restrict the management VLAN with an ACL (admin host only, no internet), turn on OSPF authentication, and link this campus to my real lab with FRR.

## More exercises (drafts, not run)

Added from the [network operations plan](network-operations.md). These commands are from memory of standard IOS syntax; I check each one on the platform version I run before relying on it.

| Fault or exercise | First command to run |
|---|---|
| EIGRP neighbour not forming (mismatched AS number or K values) | `show ip eigrp neighbors` |
| Redistribution between OSPF and EIGRP creates a loop or a missing route | `show ip route` on both sides |
| Dynamic ARP Inspection drops a legitimate host (missing DHCP snooping binding) | `show ip arp inspection` |
| Storm control shuts a port during a broadcast test | `show storm-control` |
| 802.1X client rejected: wrong shared secret, then server unreachable | `show dot1x all` |
| QoS: mark a voice-like stream, congest the link, measure loss and delay with and without the policy | `show policy-map interface` |
| Multicast: group joins but no traffic (IGMP snooping or PIM neighbour missing) | `show ip igmp snooping groups`, `show ip pim neighbor` |

Each fault I plant gets a [write-up](../reference/evidence-writeup.md) that says it was planted.

## Related

- Break-and-fix practice and packet-capture analysis that use these labs: [network projects](network-projects.md).
- The wider network lab list: [network engineering labs](network-engineering-labs.md).
- Where the simulated campus fits in the larger target design: [enterprise architecture plan](enterprise-architecture.md).
