# Lab Task Debrief — NetBird remote access into the homelab (after WireGuard/OpenVPN were blocked)

## 0. Task identifier

**Date:** 2026-09-20 to 2026-10-12
**Task/lab name:** NetBird mesh VPN with an Ubuntu routing-peer VM into the 10.10.0.0/16 homelab
**Related project:** Termless Lab remote access (follows the WireGuard debrief)
**Time spent:** (fill in)

---

## 1. What was I trying to do?

Reach the homelab (VLANs 10/20/30/40) remotely without inbound port forwarding, because the ISP blocks inbound traffic (see the WireGuard debrief).

---

## 2. What did I actually do?

1. Chose self-hosting the NetBird control plane on an Oracle Cloud free-tier VM. Blocked twice: no free ARM (A1.Flex) capacity in Toronto, then the tenancy's region-subscription quota stopped me adding a second region. Pivoted to the hosted NetBird SaaS control plane (self-hosting parked).
2. Built `netbird-router`, an Ubuntu Server VM in Proxmox (vmbr1, VLAN tag 20), static IP `10.10.20.50/24` (see netplan debrief).
3. Installed the NetBird client, enrolled it with a setup key, confirmed `Management/Signal: Connected`.
4. Re-read NetBird's current docs and found **Network Routes are deprecated in favour of Networks**; rebuilt the config that way: groups (`homelab-routers`, `homelab-resources`, `remote-clients`), a Network `homelab` with a resource `10.10.0.0/16`, an access policy `remote-clients` to `homelab-resources`, and the router VM as routing peer.
5. Enrolled the domain client VM (`DESKTOP-J2IQ606`) as a second peer. **Status:** both peers enrolled but showing *Idle* (lazy connection) with 0 B transferred, so I have **not yet proven** access from outside the lab. The Networks page shows no routing peer attached to `homelab`, and the router VM's `ip_forward` reads `0` (see Current state).

```
sudo netbird up --setup-key <key>          # router VM enrolment (key never recorded here)
sudo netbird status -d                     # Management/Signal/Relays, peer status, Networks
cat /proc/sys/net/ipv4/ip_forward          # routing peer needs forwarding enabled
```

---

## 3. What broke — on purpose or not?

**Broke on purpose? (Y/N):** N

**What was the failure signature?** Several, in sequence: Oracle `Out of capacity for shape VM.Standard.A1.Flex`; tenancy region-subscription quota error; router VM `Destination Host Unreachable` from its own IP after 12 idle days (VLAN tag); my own instructions using the deprecated Routes model; dashboard layout changes (Setup Keys moved into Settings).

**How did I diagnose it?** Capacity and quota errors were provider limits, not config faults; I switched approach rather than fight them. For the router VM, gateway ping first, then the application. For the Routes/Networks mismatch, I read the current docs after a dashboard mismatch instead of trusting earlier instructions.

**Root cause:** Not one cause. The core lesson is that a design problem (ISP blocks inbound) was solved by changing the connection direction (outbound-initiated, relay fallback) rather than fixing the block. The detours were provider capacity, a recurring VLAN tag fault, and stale instructions on a fast-moving product.

**Fix:** Hosted control plane + routing peer + Networks/groups/policy.

---

### Evidence (screenshots)

![Oracle private IPv4 subnet dropdown greyed out](../images/oracle/private-ipv4-subnet-dropdown-greyed.png){ width="760" }
*Figure: Oracle instance wizard: the private IPv4 prefix dropdown was greyed out until a subnet existed.*

![Oracle subnet list empty](../images/oracle/subnet-no-matches-found.png){ width="760" }
*Figure: "No subnets available for this VCN in the selected compartment" before the subnet was created manually.*

![netbird status showing Management disconnected](../images/netbird/router-management-disconnected-dns-failure.png){ width="760" }
*Figure: Router VM: `netbird status` shows Management and Signal disconnected; DNS lookups for `api.netbird.io` fail (also a mistyped `--on-pager` flag).*

### Current state (19 Oct 2026)

![NetBird Networks page: homelab network with 1 resource, 1 policy, no routing peers](../images/netbird/networks-homelab-no-routing-peer.png){ width="760" }
*Figure: Networks → `homelab`: Resources 1, Policies 1, **Routing Peers: none** (only an "Add" button).*

![NetBird policies list](../images/netbird/policies-list.png){ width="760" }
*Figure: Policies: `homelab-resources Access` (remote-clients to homelab-resources) plus the account's **Default** policy (All to All).*

![NetBird policy edit dialog](../images/netbird/policy-edit-all-protocols.png){ width="760" }
*Figure: Policy editor: Protocol **ALL**, ports disabled, policy enabled. This is the broad policy I still need to tighten.*

Router VM output (`netbird status -d`, peer public keys omitted):

```
Management: Connected to https://api.netbird.io:443
Signal:     Connected to https://signal.netbird.io:443
NetBird IP: 100.107.62.25/16      Interface: wt0     Lazy connection: false
Peers count: 0/2 Connected        (both peers Idle, 0 B received / 0 B sent)
Networks: -
ip_forward: 0
Daemon 0.80.0 (0.81.2 available)
```

Three findings from this evidence that I am fixing before calling the remote-access lab done:

1. **No routing peer on the `homelab` network.** Without it the resource `10.10.0.0/16` has nothing to route through. Fix: Networks → homelab → Routing Peers → Add → pick `netbird-router`.
2. **`net.ipv4.ip_forward` is `0`** on the router VM. A routing peer must forward packets. Fix: `echo 'net.ipv4.ip_forward=1' | sudo tee /etc/sysctl.d/99-ip-forward.conf && sudo sysctl --system`.
3. **The Default All-to-All policy is still enabled**, which makes the "default-deny" design in this debrief untrue for the account. Fix: delete or disable it after the scoped policy is proven.

---

## 4. What would I do differently next time?

- Check the vendor's current docs before building, especially for SaaS products that redesign dashboards and deprecate features.
- Have a no-quota fallback ready when depending on free-tier cloud capacity.
- Build the router VM's monitoring in first so a drifted VLAN tag is noticed immediately.
- Tighten the lab policy from `All` protocol to specific ports once the path is proven.
- Check the whole chain (routing peer attached, forwarding on, policy scoped) before declaring it working, and test from a device that is genuinely outside the lab.

---

## 5. Real-world context

Named public incident: **not found yet.**

**Link:** [How Routing Peers Work – NetBird Docs](https://docs.netbird.io/manage/networks/how-routing-peers-work) (design reference, not a postmortem)
**Connection:** Remote-access designs commonly use the same pattern: routing peers inside the site, default-deny policies, and outbound-initiated connectivity so no inbound firewall holes are needed.

---

## 6. Explain it to a junior colleague

Normal VPNs need the office to accept incoming connections, which fails if the ISP blocks them. NetBird flips it: every device connects out to a coordination service, and the devices then set up direct tunnels (or a relay) with each other. A small Linux VM inside the network acts as the doorway into the whole network, and a policy says which groups of people may go through it. Nothing is allowed by default; you have to create the group, the resource, and the policy.

---

## 7. Variation test (do this on a later pass, not required same-day)

**Variable changed:** (planned) After the routing peer is attached and forwarding is on, test from a laptop on a different network, then remove the access policy and confirm access stops while the peer stays connected, then restore it scoped to specific ports only.
**Result:** (pending)

---

## 8. Tags

`#mesh-VPN` `#NAT-traversal` `#routing-peer` `#default-deny-policy` `#groups-and-policies` `#outbound-initiated-connectivity` `#vendor-docs-drift` `#cloud-capacity-quota` `#lazy-connection`
