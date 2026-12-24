# Lab As-Built Record

**Purpose:** one place that says what my lab *is right now*. Debriefs say what happened and what I learned; this page says what exists. I update it in the same sitting as any change and add a line to the change log.

**Rules:** no passwords, setup keys, tokens or recovery codes here. Items marked `(fill in)` or `(confirm)` are not verified yet.

Last verified: 2026-10-24

---

## 1. Topology

```
Home router / ISP (inbound blocked)
        |
     vmbr0  (Proxmox WAN bridge, nic0)
        |
  [OPNsense VM 104]  --- WAN: vmbr0
        |
     vmbr1  (VLAN-aware trunk, no physical port)
        |-- VLAN 10  MGMT
        |-- VLAN 20  SERVERS      DC01, netbird-router
        |-- VLAN 30  WORKSTATIONS domain client, Ubuntu admin machine
        |-- VLAN 40  DMZ          test VM

Remote access: devices --(outbound)--> NetBird cloud control plane
               <--direct/relay--> netbird-router (10.10.20.50) --> lab
```

## 2. Networks

| VLAN | Name | Subnet | Gateway (OPNsense) | DHCP | Notes |
|---|---|---|---|---|---|
| 10 | MGMT | 10.10.10.0/24 | 10.10.10.1 | (fill in) | |
| 20 | SERVERS | 10.10.20.0/24 | 10.10.20.1 | (fill in range) | Static: DC01 .10, netbird-router .50 |
| 30 | WORKSTATIONS | 10.10.30.0/24 | 10.10.30.1 | Kea (fill in range) | Admin VM reserved at 10.10.30.10; domain client at 10.10.30.103 |
| 40 | DMZ | 10.10.40.0/24 | 10.10.40.1 | DHCP (seen 10.10.40.100) | Used for DNS/routing tests |

Numbering rule: VLAN ID = third octet, one /24 per VLAN ([why](design-rationale.md)).

DNS: Unbound on OPNsense; AD DNS on DC01 (10.10.20.10) for `TermlessSolution.local`.

Proxmox host: PVE kernel 7.0.14-6-pve, `vmbr0` 192.168.0.100/24 via 192.168.0.1 on `nic0`; `vmbr1` VLAN-aware (VIDs 2-4094) with no physical port.

![Proxmox Network tab](images/proxmox/web-network-bridges.png){ width="760" }
*Figure: Proxmox Network tab on node `pve`.*

## 3. Hosts

| Host | Role | OS | Network (bridge / VLAN) | VM ID | vCPU / RAM / disk | Backup |
|---|---|---|---|---|---|---|
| Proxmox host `pve` | Hypervisor (pve-manager 9.2.5, kernel 7.0.14-6-pve) | Proxmox VE | 192.168.0.100 on vmbr0 | n/a | (fill in) | n/a |
| VM100debian | Debian test VM in the DMZ (hostname `termlesssolution`, 10.10.40.100) | Debian 13 | vmbr1, VLAN 40 | 100 | 2 / 2 GiB / 32 GB | None yet |
| WindowsServer (DC01) | AD DS + DNS, forest `TermlessSolution.local` | Windows Server 2025 Standard (**evaluation**) | vmbr1, VLAN 20, 10.10.20.10 static | 101 | 4 / 4 GiB / 32 GB, UEFI + TPM, e1000 NIC (**stopped on 24 Oct**) | None yet |
| Windows | Windows 11 VM | Windows 11 25H2 | vmbr1, VLAN 30 | 102 | 3 / 4 GiB / 2 x 32 GB, UEFI + TPM | None yet |
| OPNsense | Firewall / router / DHCP / DNS | OPNsense (fill in version) | net0 vmbr0 (WAN); net1 vmbr1 untagged trunk | 104 | 2 (2 sockets x 1) / 4 GiB / 20 GB | Config export: (fill in date) |
| Ubuntu | Ubuntu admin machine (opens OPNsense GUI, runs checks) | Ubuntu | vmbr1, VLAN 30 | 105 | 2 / 6 GiB / 32 GB | None yet |
| Windows2 | Windows 11 VM | Windows 11 25H2 | vmbr1, VLAN 30 | 107 | 3 / 4 GiB / 32 GB, UEFI + TPM | None yet |
| netbird-routing | NetBird routing peer (`netbird-router`, 10.10.20.50) | Ubuntu Server | vmbr1, VLAN 20 (NetworkManager renderer) | 108 | 2 / 6 GiB / 32 GB | None yet |
| DESKTOP-J2IQ606WIN | Domain-joined client `DESKTOP-J2IQ606` | Windows 11 | vmbr1, VLAN 30, DHCP | 109 | 8 (2 sockets x 4) / 8 GiB / 50 GB, UEFI + TPM | None yet |
| pihole (container) | Pi-hole DNS ad-blocker, LXC created from a community script | Debian (unprivileged LXC) | vmbr0, no tag (flat home network), DHCP, starts on boot | CT 106 | 1 core / 512 MiB RAM / 2 GB disk | None yet |

**Observations from the VM configs (24 Oct):**
- VM 100 and the Pi-hole container (CT 106) are on `vmbr0` with no VLAN tag, so they sit on the flat home network and are **not behind OPNsense**. VM 100 is to be moved onto a VLAN.
- Every Windows and Ubuntu client sits on VLAN 30; only DC01 and `netbird-router` are on VLAN 20.
- DC01 carries a leftover cloud-init drive (`ide1`) and cloud-init user settings that a Windows Server does not need; I will remove them (the password is never published).
- The network device model is `e1000` on the Windows VMs and `virtio` on the Linux VMs and OPNsense.
- Installer ISOs are still attached to VMs 100, 102 and 107.

![Proxmox VM list](images/proxmox/vm-list-tree.png){ width="300" }
*Figure: VM inventory on node `pve` (24 Oct). VM 101 is "WindowsServer" (DC01), 108 is `netbird-routing`.*

![OPNsense VM hardware](images/proxmox/vm104-opnsense-hardware.png){ width="760" }
*Figure: VM 104 (OPNsense) hardware tab.*

![DC01 hardware](images/proxmox/vm101-dc01-hardware-tag20.png){ width="760" }
*Figure: VM 101 (DC01): vmbr1, VLAN tag 20.*

![netbird-router hardware](images/proxmox/vm108-netbird-routing-hardware-tag20.png){ width="760" }
*Figure: VM 108 (`netbird-router`): vmbr1, VLAN tag 20.*

**Note:** DC01 runs a Windows Server evaluation licence (about 89 days left on 19 Oct 2026). I need to rearm or rebuild before it expires.

## 4. Identity

- Forest/domain: `TermlessSolution.local`; DC01 is the only DC (no redundancy).
- DC01 address is static (`Manual`), confirmed with `Get-NetIPAddress`:

```
InterfaceAlias               IPAddress     PrefixOrigin
Ethernet                     10.10.20.10   Manual
Loopback Pseudo-Interface 1  127.0.0.1     WellKnown
```

![DC01 static address](images/active-directory/dc01-ip-static-manual.png){ width="760" }
*Figure: PowerShell on DC01 showing the static address.*

- OU structure: one custom OU, `HQ`, plus the default containers (Domain Controllers, Computers, Users, and so on).

![ADUC OU tree](images/active-directory/aduc-ou-tree.png){ width="760" }
*Figure: Active Directory Users and Computers.*

- GPOs: Default Domain Policy, Default Domain Controllers Policy, and `GPO-OpenVPN-Deploy` (linked to `HQ`, security filtering: Authenticated Users).

![GPMC GPO list](images/active-directory/gpmc-gpo-list.png){ width="760" }
*Figure: Group Policy Management.*

- **Group Policy result, 28 Oct (after moving the computer into `HQ`):** `gpresult` shows `CN=DESKTOP-J2IQ606,OU=HQ,...` with **GPO-OpenVPN-Deploy** and Default Domain Policy applied, and the OpenVPN Connect client now appears on the desktop, so the GPO deployed the software.

![gpresult after the move](images/active-directory/gpresult-hq-ou-openvpn-gpo-applied.png){ width="760" }
*Figure: Applied Group Policy Objects now include `GPO-OpenVPN-Deploy`.*

- **Earlier result (19 Oct, `gpresult`):** the computer `DESKTOP-J2IQ606` lives in `CN=Computers`, so only **Default Domain Policy** applied. `GPO-OpenVPN-Deploy` did not apply because it is linked to the `HQ` OU and the computer is not in it. Policy was applied from `DC01.TermlessSolution.local` at 01:21, so DNS and domain connectivity are working. Fix: move the computer object into `HQ` (or link the GPO higher), then run `gpupdate /force` and re-run `gpresult /r`.
- A drive-mapping preference is not visible in the GPO list, so I have not built or verified one.
- Entra: a NetBird SSO sign-in hit AADSTS50105 (user not assigned to the enterprise application). The screenshot came from a different organisation's tenant, so it is not published here.

## 5. Firewall rules (from a rule export, 24 Oct)

Interface names: `opt1` MGMT, `opt2` SERVERS, `opt3` WORKSTATIONS, `opt4` DMZ, `opt5` WireGuard. All rules are Quick, so the first match wins. Floating rules are evaluated **before** interface rules.

| Seq | Interface | Action | Source | Destination | Port | Description |
|---|---|---|---|---|---|---|
| 1 | LAN | pass | LAN net | any | any | Default allow LAN to any (IPv4) |
| 11 | LAN | pass | LAN net | any | any | Default allow LAN to any (IPv6) |
| 111 | MGMT | pass | MGMT net | any | any | Allow MGMT to anywhere (testing) |
| 211 | DMZ | pass | DMZ net | any | any | Allow DMZ to anywhere (testing) |
| 311 | SERVERS | pass | SERVERS net | any | any | Allow SERVERS to anywhere (testing) |
| 411 | WORKSTATIONS | pass | WORKSTATIONS net | any | any | Allow WORKSTATIONS to anywhere (testing) |
| 511 | WAN | pass | any | WAN address | UDP `Wireguard_Port` | Allow WireGuard handshake |
| 611 | WireGuard | pass | any | WireGuard net | any | Allow WireGuard clients to reach internal networks |
| 711 | WAN | pass | any | any | UDP `openvpn` (1194) | Allow OpenVPN |
| 911-1411 | Floating (source WORKSTATIONS or `Admin_Host`) | pass | see list below | | | WORKSTATIONS allow rules |
| 1511-1611 | Floating | **block** | WORKSTATIONS net | This Firewall (GUI ports); `Internal_Nets` | | WORKSTATIONS block rules |
| 811 | Floating | **block** | SERVERS net | This Firewall | TCP `OPNsense_GUI_Ports` (80, 443) | (no description) |

Status: the Floating rule 811 was originally **Pass** and was changed to **Block** on 24 Oct. It works even though SERVERS rule 311 allows everything, because Floating Quick rules are matched first. Nmap from VLAN 20 confirmed 80/443 filtered, 53 open ([debrief](debriefs/debrief-opnsense-gui-exposure.md)).

**WORKSTATIONS rules (added 25-27 Oct, created as Floating rules, first match wins):** pass DNS to the firewall (TCP/UDP 53); pass ping to the firewall; pass `Admin_Host` (10.10.30.10) to the GUI ports; pass AD TCP and UDP ports to `DC01_Host`; pass ping to DC01; block GUI ports to the firewall; block everything else to `Internal_Nets`; allow-all (rule 411) remains last, so the VLAN is effectively internet-only. Verified: ping to 10.10.20.50 blocked, DC01 ports reachable. See the [debrief](debriefs/debrief-workstation-segmentation.md).

**SERVERS rules (added 28-29 Oct, also Floating):** pass DNS and ping to the SERVERS gateway address; pass `NetBird_Router` (10.10.20.50) to `Internal_Nets` (temporary, logged); block SERVERS to `Internal_Nets` (logged); block SERVERS to the firewall GUI (SERVERS interface rule, logged). Verified: DC01 reaches only its gateway and the internet, the GUI is blocked from VLAN 20, the admin VM (10.10.30.10) keeps GUI access. See the [debrief](debriefs/debrief-servers-segmentation.md).

**DMZ rules (added 1 Nov, on the DMZ interface):** pass DNS and ping to the DMZ gateway address; block TCP to the firewall GUI ports (logged); block everything to `Internal_Nets` (logged); allow-all stays last, so the DMZ is internet-only. Verified from VM 100 on VLAN 40. See the [debrief](debriefs/debrief-dmz-segmentation.md).

Review findings (to fix, in this order):
1. MGMT is still "allow to anywhere (testing)". WORKSTATIONS, SERVERS and DMZ are segmented.
   - The admin VM's time sync to its gateway (UDP 123) is being blocked; add an NTP pass rule per VLAN.
2. The GUI is still reachable from DMZ and MGMT.
3. Rule 611 has destination `WireGuard net` (the tunnel only) and source `any`; it should be source WireGuard net to the internal networks.
4. Rule 711 uses destination `any` instead of the WAN address.
5. No rule has logging enabled, and rule 811 has no description.
6. My ISP blocks inbound traffic, so the WAN WireGuard and OpenVPN rules do nothing useful; disable them if I am not using them.

Known exposure from scans (12 and 13 Oct, from `netbird-router`): OPNsense GUI on 80/443 reachable from VLAN 20 (since fixed); DC01 exposes standard AD ports including WinRM 5985.

## 6. Remote access (NetBird)

- Control plane: hosted at app.netbird.io (self-hosting on Oracle free tier parked after capacity and region-quota blockers).
- Groups: `homelab-routers`, `homelab-resources`, `remote-clients`. Network `homelab` with resource `10.10.0.0/16`.
- Policies: `homelab-resources Access` (`remote-clients` to `homelab-resources`, protocol **ALL**) and the account's **Default** All-to-All policy (still enabled).
- Enrolled peers: `netbird-router` and `desktop-j2iq606`. Both showed *Idle* (0 B transferred) on 19 Oct.
- **Current state: not proven working.** Networks page shows no routing peer on `homelab`, and `ip_forward` is `0` on the router VM. See the [NetBird debrief](debriefs/debrief-netbird-remote-access.md).
- A setup key was exposed in a chat on 2026-10-10; it must be revoked (confirm done).
- Secrets live in: (fill in, password manager name).

## 7. Open items

- [x] Change the floating GUI rule from Pass to Block; re-scan (done 24 Oct)
- [ ] Confirm the GUI still opens from the WORKSTATIONS VLAN
- [ ] Move VM 100 onto a VLAN
- [x] WORKSTATIONS segmentation (Oct 2026)
- [x] SERVERS segmentation (Oct 2026)
- [x] DMZ segmentation (Nov 2026)
- [x] NTP pass rule to each VLAN gateway (WORKSTATIONS and SERVERS working 15 Dec; DMZ and MGMT rules corrected but not re-tested)
- [x] Windows clients about 3 hours out: time zone fixed on DC01 and one client; DC01 syncs externally, the client from DC01 (15 Dec)
- [x] NetBird peer traffic on UDP 51820 between SERVERS and WORKSTATIONS is blocked: accepted, NetBird uses its relay (checked 16 Dec)
- [ ] NetBird: login expiry on infrastructure peers, remove the old phone peer, update the client agent
- [ ] Log MGMT, then restrict it (admin host and required services only, no direct internet)
- [ ] Narrow the temporary NetBird router rule once remote access works
- [ ] Give the two Ubuntu VMs different hostnames
- [ ] Recreate the WORKSTATIONS rules on the interface tab instead of Floating
- [x] Move the domain client into the HQ OU (done 28 Oct; GPO applied)
- [ ] Remove the leftover cloud-init drive from DC01
- [ ] Add `netbird-router` as routing peer on the `homelab` network; set `net.ipv4.ip_forward=1`
- [ ] Test remote access from a laptop on a different network
- [ ] Tighten the NetBird policy; remove or disable the Default All-to-All policy
- [ ] Revoke the exposed setup key (confirm)
- [ ] Rearm or rebuild DC01 before the evaluation licence expires
- [ ] Back up the OPNsense config and test a restore
- [ ] Wireshark exercise on the domain client

## 8. Change log

| Date | Change | Why | Debrief |
|---|---|---|---|
| 2026-10-12 | NetBird peers enrolled; routing design built | WireGuard blocked by ISP | [NetBird remote access](debriefs/debrief-netbird-remote-access.md) |
| 2026-10-12/13 | Nmap scans of VLAN 20; GUI block rule added | Reduce admin-plane exposure | [GUI exposure](debriefs/debrief-opnsense-gui-exposure.md) |
| 2026-10-17 | This file created | No single current-state record existed | n/a |
| 2026-10-24 | GUI rule set to Block, verified with Nmap; VM inventory captured | Close the exposure finding | [GUI exposure](debriefs/debrief-opnsense-gui-exposure.md) |
| 2026-11-03 | NTP pass rules added for WORKSTATIONS (sequence 1050) and SERVERS (1750), placed above the Internal_Nets blocks. WORKSTATIONS answers NTP; SERVERS test pending | Time sync to the gateway was being blocked | n/a |
| 2026-12-15 | The SERVERS NTP rule was recreated as a Floating rule (Interface empty) below the Floating block; DMZ and MGMT NTP rules corrected (port moved to the destination field); DC01 set to external time; one Windows client set to the domain hierarchy; client renamed WINCLIENT4 | A Floating block above interface-tab pass rules was beating them | Duplicate NTP rules removed; see the [time debrief](debriefs/debrief-ntp-floating-rule-order.md) |
| 2026-10-19 | Evidence added; GUI rule found to be Pass; NetBird gaps found; GPO scope checked | Verify instead of assume | as above |

## 9. Evidence gallery

### OPNsense GUI rule (19 Oct)

See the [GUI exposure debrief](debriefs/debrief-opnsense-gui-exposure.md) for the rule, alias and Live View screenshots.

### Proxmox host (console)

![Proxmox console showing the interface list and /etc/network/interfaces](images/proxmox/console-login-and-interfaces-file.jpg){ width="700" }
*Figure: `vmbr0` static on `nic0`; `vmbr1` has no physical port, is VLAN-aware (VIDs 2-4094) and is commented as "Trunk to OPNsense LAN, VLANs 10/20/30/40".*

The `ip a` output in this capture also shows a `tailscale0` interface, so **Tailscale is installed on the Proxmox host** (current status: fill in).

### Active Directory

![DC01 DNS zones](images/active-directory/dc01-dns-zones.png){ width="760" }
*Figure: `Get-DnsServerZone` on DC01: `TermlessSolution.local`, `_msdcs.TermlessSolution.local` (AD-integrated) plus reverse zones; the DNS service is Running.*

![Domain join NetBIOS warning](images/active-directory/domain-join-netbios-warning.png){ width="760" }
*Figure: joining the domain from a client named `TermlessSolutionWindows`: Windows warns the NetBIOS name is limited to 15 characters and shortens it. Harmless, but the reason to keep client names short. (The client shown later in this lab is `desktop-j2iq606`; fill in whether it was renamed.)*

### DNS and routing from a VM on VLAN 40 (2026-09-07)

![resolvectl status on a DMZ VM](images/ubuntu-dns/resolvectl-status-dmz-vm.png){ width="760" }
*Figure: the VM uses 10.10.40.1 as DNS server with search domain `internal`.*

![resolv.conf and successful pings](images/ubuntu-dns/resolv-conf-and-pings-succeed.png){ width="760" }
*Figure: from the same VM, `ping 8.8.8.8` and `ping 10.10.20.1` (OPNsense's own SERVERS-side address) both succeed. Worth re-checking in the segmentation test: this is the firewall's address, not a host on VLAN 20.*

![resolv.conf and ip route](images/ubuntu-dns/resolv-conf-and-ip-route.png){ width="760" }
*Figure: default route via 10.10.40.1 on `ens18`, DHCP-assigned 10.10.40.100.*

### OpenVPN on OPNsense (attempted, Sep 2026)

![OPNsense certificate list](images/opnsense/certificates-web-gui-openvpn.png){ width="760" }
*Figure: Web GUI certificate plus an OpenVPN server certificate (valid from 4 Sep 2026) and a client certificate issued by `HomelabCA` (valid from 7 Sep 2026, expiring 9 Oct 2027).*

![Reissue client certificate](images/opnsense/openvpn-client-certificate-reissue.png){ width="600" }
*Figure: client certificate `OpenVPN-Client-01`: RSA-2048, SHA256, 397-day lifetime.*

![OpenVPN export validation error](images/opnsense/openvpn-export-hostname-validation-error.png){ width="600" }
*Figure: exporting the client config failed until the server hostname was filled in (`openvpn_export.hostname: A value is required`).*

### WAN interface

![OPNsense WAN interface overview](images/opnsense/wan-interface-overview.png){ width="760" }
*Figure: `vtnet0` WAN on DHCP from the home LAN (192.168.0.x), default route via 192.168.0.1.*
