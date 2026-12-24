# Plan: Linux administration (RHCSA track)

My lab is mostly Windows and OPNsense. My Linux so far is Ubuntu: an admin VM, the NetBird router and a Pi-hole container. I want hands-on practice with Red Hat's way of doing the same jobs: users and sudo, storage, services, time, networking, SELinux and recovery. Status: 🔲 planned; nothing here is built yet.

The RHCSA exam (EX200) is the target. According to Red Hat's exam page it is based on RHEL 10 and is performance-based: no internet, no notes, the product documentation is available, and every configuration must still work after a reboot. I will check the page again before booking, because objectives change between versions.

## Setup

| Item | Plan |
|---|---|
| Operating system | RHEL 10 under the free Red Hat Developer Subscription for Individuals (up to 16 systems, self-supported). AlmaLinux or Rocky 10 are fine for practising the same commands |
| VM | 2 vCPU, 2-4 GiB RAM, a 20 GiB system disk and two or three extra virtual disks for storage drills. I will check the installer's minimums |
| CPU type | RHEL 10 needs an x86-64-v3 CPU. In Proxmox I set the VM's CPU type to `x86-64-v3` or `host`. Reports on the Proxmox forum show guests failing to boot with the default type, and the physical CPU must support AVX2 |
| Network | VLAN 20 (SERVERS), the same VLAN as the domain controller, so a later domain join needs no firewall rule. My SERVERS rules still block connections to other internal networks |
| Safety | Snapshot before every exercise. Run the VM only while practising |
| Exam-style rules | No internet or notes during drills, only `man` pages and `/usr/share/doc`. Reboot and re-check every change. Time-box each task |

## What I will practise, mapped to my lab

| Area | What I already have | What is new | Where |
|---|---|---|---|
| Essential tools, SSH, permissions | Ubuntu admin VM, SSH, Nmap, `/dev/tcp` port tests | Drills using documentation only | RHEL VM |
| Software | `apt` | `dnf`, repository files, Flatpak | RHEL VM |
| Shell scripts | One-off loops | Real scripts with arguments and tests | [`segmentation-check.sh`](../scripts/linux/segmentation-check.sh) |
| Operating a system | None on RHEL | Boot targets, root recovery with `rd.break`, journals, tuning profiles, process priority | Proxmox console and snapshots |
| Storage and file systems | None | GPT, LVM, XFS and ext4, swap, `fstab` by UUID, NFS, autofs | Extra virtual disks |
| Time and scheduling | My NTP rule work and a Windows clock offset | `chronyd`, systemd timers, cron and at | RHEL VM |
| Networking | The [netplan and NetworkManager debrief](../debriefs/debrief-netplan-networkmanager-renderer.md) | `nmcli`, IPv6, `firewalld` zones | RHEL VM, scanned from another VLAN 20 host |
| Users and privilege | Active Directory users | Local users, password ageing, `visudo`, `sudoers.d` | RHEL VM |
| Security | Firewall rule verification with Nmap | SELinux contexts, `restorecon`, port labels, booleans | A web service on a non-standard port |

## First exercises, in order

1. **Time against my firewall.** Point `chronyd` at `10.10.20.1` and read `chronyc sources -v` and `chronyc tracking`. This also tests my SERVERS NTP rule from a second operating system. The Windows side is already fixed (the [time debrief](../debriefs/debrief-ntp-floating-rule-order.md)), so this is a second-operating-system check of the same Floating rule and the firewall's NTP service.
2. **Users, groups, sudo and SSH keys.** I will break `sudoers` on purpose and repair it from the console.
3. **`firewalld`, checked from outside.** Add and remove services, runtime versus permanent, then scan the VM. OPNsense is the network firewall and `firewalld` is the host firewall, so they back each other up.
4. **Storage.** Partition, build LVM, make XFS and ext4 file systems, add swap, grow a mounted volume. Break `fstab` and recover from emergency mode.
5. **SELinux.** Serve a page from a non-default directory and port, and fix it with the proper labels instead of turning SELinux off.
6. **Boot recovery.** Reset a root password, change the default target, edit the bootloader.
7. **Scripts.** Use the segmentation checker (below).
8. **NFS and autofs** between two VMs.

After the AD build I plan to join the VM to `TermlessSolution.local` with `realm` and SSSD. That is outside the exam objectives but it is how Linux and Windows meet in a real office.

## Segmentation checker

[`segmentation-check.sh`](../scripts/linux/segmentation-check.sh) reads a list of targets and ports and compares what my firewall should do with what it does. It uses bash's `/dev/tcp`, so it works on a minimal install with no Nmap or curl. Sample expectations: [WORKSTATIONS](../scripts/linux/segmentation-expectations.workstations.sample.csv) and [SERVERS](../scripts/linux/segmentation-expectations.servers.sample.csv).

| Result | Meaning |
|---|---|
| OPEN | The connection worked |
| CLOSED | The host refused, so the packet got through |
| FILTERED | It timed out, so the firewall dropped it |
| UNREACHABLE | No route or lookup failed: a routing or VLAN fault, always reported as a mismatch |

I tested it on localhost for open and refused ports. I have not yet run the timeout path or the real lab lists, and the lists are my reading of my own rules, not proof. It checks TCP only.

## Break-fix list

Each becomes a debrief with a variation test: a typo in `fstab`; a service that is not enabled and dies after reboot; a `firewalld` rule added at runtime only; a wrong SELinux context after moving files; a non-standard port without a label; a forgotten root password; `/var` full; a cron job that fails because of `PATH`; wrong permissions or context on `authorized_keys`; `chronyd` pointed at a blocked server; a `sudoers` syntax error.

I will not book the exam until I pass two timed practice runs. Price and length are on Red Hat's booking page.

## Related

- Scheduled jobs, RAID practice and container hosting on Linux: [platform skills](platform-skills.md).
- Evidence for hardening controls: [control evidence](control-evidence.md).
- Linux and web basics come before the agent-security plan: [securing AI systems](ai-security.md#before-i-start).
