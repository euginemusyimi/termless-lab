# Plan: six network projects

A multi-site office, a break-and-fix practice routine, DNS in a segmented lab, reading packet captures, tracing one packet from end to end, and automatic firewall configuration backups. Most of the groundwork exists in the lab already, so this page says what is new for each project, what I built to support it, and how I will prove it worked.

Status: 🔲 planned unless stated. Two scripts are built and unit-tested: a packet-capture summariser and a firewall configuration backup tool. The tests use made-up captures and a fake local server. I have not run either one against my real network or firewall yet.

| # | Project | Already in the lab | New in this plan | Status |
|---|---|---|---|---|
| 1 | Multi-site office | VLANs 10/20/30/40 at the main site; [lab 4](network-engineering-labs.md) lists site-to-site IPsec | A branch site on its own bridge, a tunnel to it, and tests that prove traffic really crosses | 🔲 |
| 2 | Break-and-fix | Ten [debriefs](../debriefs/index.md), a [gateway runbook](../runbooks/gateway-unreachable.md), Cisco-style faults in the [campus simulation](campus-simulation.md) | A catalogue of 12 host-and-firewall faults and a fixed method | 🔲 |
| 3 | Segmented lab and DNS | Four VLANs with rules, Unbound on the firewall, AD DNS on `DC01` | Six DNS drills | 🔲 |
| 4 | Decode a capture | none | [`pcap_summary.py`](../scripts/network/pcap_summary.py), a practice capture, and a Wireshark routine | 🟡 tool built and tested; no real capture yet |
| 5 | Packet end to end | `traceroute` helped find the VLAN fault | A capture at four points and a ledger of what changes at each | 🔲 |
| 6 | Configuration backup | none | [`opn_backup.py`](../scripts/network/opn_backup.py), a nightly timer, and a restore test | 🟡 tool built and tested; not run on the firewall |

## 1. Multi-site office

Design first. The branch is a second small office that reaches the main site only through a tunnel.

| Item | Plan |
|---|---|
| Branch bridge | A new Proxmox bridge `vmbr2` with no physical port, so nothing leaves the host |
| Branch firewall | A second OPNsense VM with a branch LAN and one client VM |
| Transit network | A small private network on `vmbr2` that stands in for the internet between the two firewalls; the main firewall gets a second virtual network card on it |
| Address block | `10.80.0.0/16` for the branch (USERS `10.80.10.0/24`, management `10.80.99.0/28`). Already used: `10.10.0.0/16` (main lab), `10.60.0.0/16` (campus simulation), `10.70.0.0/16` (Azure). NetBird uses a different range again, and I will check my home router's range before I build, because overlapping ranges break routing |
| Tunnel | IPsec between the two firewalls. I will read the current OPNsense IPsec documentation when I build it and choose between route-based and policy-based from what my version supports |
| Rules | Branch users may reach one server port at the main site and nothing in management. The main site may not reach the branch except by a rule I write down |

Tests, each with its evidence:

1. The tunnel shows as established on both firewalls. That alone proves nothing.
2. A branch client reaches the allowed server port, and the firewall log on the main site shows the match.
3. The same client is refused on a port I did not allow, and the log shows the block.
4. `traceroute` from the branch client shows the expected hops.
5. Path size: a large ping with the "do not fragment" flag finds the largest packet that fits through the tunnel. On Linux that is `ping -M do -s 1400 <host>`, on Windows `ping -f -l 1400 <host>`. A tunnel that carries small pings but stalls on big downloads is usually a packet-size problem.
6. Take the tunnel down, record what breaks and how long recovery takes after it returns.

Later, the same tunnel carries OSPF or BGP (labs 2 and 3 in the [network labs](network-engineering-labs.md)).

## 2. Break-and-fix

The method matters more than any one fault:

1. Say what I expect before I run each command.
2. Work up the layers: link light and `ip link`, then ARP and VLAN, then address and route, then port, then name and application.
3. Change one thing at a time, and undo a change that did not help.
4. Write the debrief while it is fresh, using the [debrief template](../reference/debrief-template.md).

I inject faults on a snapshot of a throwaway client VM or in the simulator. I do not break the live firewall without a [change record](../reference/change-record-template.md).

| # | Fault | How I inject it | First command | What I should see |
|---|---|---|---|---|
| 1 | Wrong subnet mask on a client | Edit the static address | `ip -br addr; ip route` | Local hosts fail, or off-subnet traffic goes to the wrong place |
| 2 | Wrong default gateway | Edit the route | `ip route; ping <gateway>` | Gateway unreachable, or no route off the subnet |
| 3 | Wrong VLAN tag on a VM network card | Change the tag in Proxmox | `tcpdump` on ports 67 and 68, then the summariser | DHCP discover with no offer |
| 4 | Wrong DNS server handed out | Change the DHCP option | `resolvectl status; dig @<server> name` | Names fail while addresses still work |
| 5 | Missing or wrong Unbound override | Remove an override | `dig name @<firewall>` | Different answers from different servers |
| 6 | Rule order: a block sits above a pass | Move a rule | Live View, then the rule's Sort order | The blocked packet names the earlier rule |
| 7 | Missing outbound NAT | Disable the rule | Capture on the WAN side | Packets leave with a private source address and get no reply |
| 8 | Packet size mismatch | Lower an MTU on one side | `ping -M do -s 1472 host` | Small pings work, large ones fail |
| 9 | Duplicate IP address | Give two hosts one address | `arping -D <ip>` | Two different MAC addresses answer |
| 10 | Clock skew | Move a Windows VM's time | `w32tm /query /status` | Kerberos errors (this one has happened for real) |
| 11 | Asymmetric route | Add a second path | Capture on both paths | Requests on one path, replies on another |
| 12 | Service down versus port blocked | Stop the service, then block the port | `nc -vz host port` | A reset comes back for a stopped service; silence for a block |

Fault 3 has already happened for real: see the [VLAN tag recurrence](../debriefs/debrief-vlan-tag-recurrence.md). Faults 6 and 10 have both happened for real: a Floating block sat above my time-server pass rule and the domain controller's clock was wrong. The write-up is [Time for the domain controller](../debriefs/debrief-ntp-floating-rule-order.md). A rule's Interface field decides whether it is Floating, and a Floating rule is evaluated before every interface rule whatever its sequence number (inferred from my own export, not checked against OPNsense documentation). The Cisco-style faults (trunks, spanning tree, OSPF timers) stay in the [campus simulation](campus-simulation.md).

## 3. Segmented lab and DNS

Already built: four segments with firewall rules, Unbound on the firewall and AD DNS on `DC01` for the `TermlessSolution.local` domain. New here are six DNS drills.

1. **Record types.** Query A, AAAA, PTR, SRV (for the domain controller) and NS records with `dig` and `nslookup`, and write down what each answer means.
2. **Forwarding.** Unbound forwards the AD zone to `DC01`, and `DC01` forwards everything else to the firewall. Test from each VLAN and note which server answered.
3. **One name, two answers.** Create an override on the firewall for a lab name and see how a client that asks `DC01` directly differs from one that asks the firewall.
4. **Break the domain controller's DNS.** Stop the DNS service on `DC01` and record exactly what fails (domain lookups, logons, joins) and what still works.
5. **Keep clients on the approved resolver.** My rules already let clients ask the firewall. I will test that a direct query to a public resolver is refused, and note the limit: encrypted DNS over HTTPS travels on port 443 and a port rule cannot stop it.
6. **Read DNS in a capture.** Capture a good lookup and a failed one (`NXDOMAIN`) and decode both with the summariser.

A design limit to record: my domain name ends in `.local`, which is also the name multicast DNS uses. I understand Microsoft's current guidance for new forests is to use a subdomain of a name I own. I will check that guidance and write down what I would do differently outside a lab.

## 4. Decode a capture

Built: [`pcap_summary.py`](../scripts/network/pcap_summary.py) reads `pcap` and `pcapng` files (Ethernet or Linux "any" captures, with VLAN tags) and reports packet counts by protocol, the busiest address pairs and anything unanswered inside the capture: ARP requests, ping, TCP connection attempts (a reset is reported separately from silence), DNS queries and error answers, DHCP stages, and NTP requests. `--list N` prints the first N decoded packets. It has 16 unit tests on synthetic captures. It reads IPv4 only: IPv6 is counted but not decoded. A request with no reply can also mean the capture started late or was taken on one side of a device, so a finding tells me where to look and nothing more.

Practice capture: [`samples/lab-sample.pcap`](../scripts/network/samples/lab-sample.pcap) is synthetic, with made-up addresses and MACs. I open it in Wireshark first and write down every problem I can find. Only then do I run the summariser and compare my list with its list.

Real captures, on a `WORKSTATIONS` client:

1. Start Wireshark, pick the client's network adapter, and start the capture.
2. Renew the address (`ipconfig /renew`), look up a name, open a connection to `DC01`, then stop the capture.
3. Use display filters one at a time: `dhcp` (older versions: `bootp`), `dns`, `arp`, `icmp`, `ntp`, and `tcp.flags.syn == 1 && tcp.flags.ack == 0` for connection attempts.
4. Use *Follow TCP Stream* on one connection and note what is readable. Anything in clear text is a finding.
5. Run the summariser on the saved file and compare.

Capture hygiene: captures can hold passwords, cookies and tokens, so they stay out of this repository (`.gitignore` excludes `*.pcap` and `*.pcapng` except the synthetic sample) and I never publish a screenshot of real payloads.

## 5. Packet end to end

One request, followed from the client to the internet and back, captured at four points:

| Point | How I capture |
|---|---|
| A. Client network card | Wireshark on the client |
| B. The client's virtual port on the Proxmox host | `tcpdump` on the VM's `tap` interface (named after the VM number and card number) |
| C. Firewall, branch-facing or client-facing VLAN interface | OPNsense *Interfaces → Diagnostics → Packet Capture* |
| D. Firewall WAN interface | The same page, WAN interface |

The test is a name lookup followed by one `curl` to a web server. I fill in one row per point from `pcap_summary.py --list`:

| Field | A | B | C | D | What I expect |
|---|---|---|---|---|---|
| Source and destination MAC | | | | | The destination MAC is the gateway's; it changes at each routed hop |
| VLAN tag | | | | | Present only where the frame travels on a tagged link |
| Source IP | | | | | Private address until NAT, the WAN address after it |
| TTL | | | | | Down by one at each router |
| Ports | | | | | Source port may change at NAT |

Then I repeat it with one fault from project 2 and find the last point where the packets still appear. That point names the hop that stops them.

## 6. Configuration backup

Built: [`opn_backup.py`](../scripts/network/opn_backup.py) downloads the running OPNsense configuration through its API and keeps dated copies. It checks that the answer really is an OPNsense configuration, saves a new copy only when something changed, writes files readable by their owner only, removes old copies beyond a limit, and prints what changed. It always verifies the firewall's certificate and has no switch to skip that check. Values of anything that looks like a secret are never printed. It has 16 unit tests against a fake local server. The files hold the firewall's secrets, so they never go in this repository (`.gitignore` and the [scan](../scripts/ci/sensitive_scan.py) both block them).

Setup, from what I read in the OPNsense forum and documentation (I will confirm each step on my version):

1. *System → Access → Users*: add a user named `backup` with a scrambled random password.
2. Edit it, open *Effective Privileges* and add the privilege that allows configuration history. Forum answers name it "Diagnostics: Configuration History".
3. Under *API keys* click **+**. The browser downloads a text file with `key=` and `secret=` lines. I move it to the backup VM, set it to mode 600, and never paste it anywhere.
4. Save the firewall's web certificate (or its CA) as a PEM file on the backup VM.
5. Install [`opn-backup.service` and `.timer`](../scripts/linux/systemd/opn-backup.service) on a management-VLAN VM. They run the tool nightly and give it the key file as a protected systemd credential.
6. Add one pass rule: the backup VM's address to *This Firewall* on the web port only. Because my other rules are Floating, it needs a Floating pass rule with a sequence number below the block rule, the same ordering problem as the time-server rule.

The endpoint is `/api/core/backup/download/this`. The older `os-api-backup` plugin endpoint is retired, and forum posts report a server error (HTTP 500) when the user lacks the right privilege.

Proof it works:

1. Run it by hand and confirm one file with mode 600.
2. Run it again with no change and confirm it saves nothing.
3. Change one firewall rule, run it again, and confirm the summary names that rule.
4. **Restore test:** import the saved file into a fresh OPNsense VM and compare the rules and interfaces with the original. A backup is proven only by a restore.
5. Copy the folder to encrypted storage off the backup VM, since a copy on the same machine does not survive that machine's loss.

## Order

1. Finish the open items first (MGMT isolation, and the rule at sequence 1911; the NetBird UDP 51820 question is settled as relay mode in the [time debrief](../debriefs/debrief-ntp-floating-rule-order.md)). The time-server rule itself works for SERVERS and WORKSTATIONS.
2. Run the capture summariser on a real capture (project 4); it supports the others.
3. Configuration backup and the restore test (project 6).
4. Packet end to end (project 5), then DNS drills (project 3).
5. Break-and-fix routine (project 2) alongside everything else.
6. Multi-site (project 1), because it needs a new bridge and a second firewall.

## What I will not claim yet

The two scripts pass their tests, which shows the logic works on made-up data. It does not show that they work on my firewall or my captures. I will call a project done when a [debrief](../reference/debrief-template.md) shows the commands, the output and what I changed.
- Planned breaks for remote access to write up (planted, and the write-up says so): a certificate or CA mismatch, and a split-tunnel route that is never pushed. Format: [evidence write-up](../reference/evidence-writeup.md).
- Running the network once it is built (source of truth, reports, lifecycle, change and rollback): [network operations](network-operations.md).
- A firewall zone and rules for an AI agent VM: [securing AI systems](ai-security.md).
- Zone-by-zone flow matrix and build phases: [enterprise architecture plan](enterprise-architecture.md).
