# Lab Task Debrief — Proxmox host lost its uplink (NO-CARRIER on nic0)

> **Draft.** Built from the console photos taken during the incident. Items marked `(fill in)` need your memory of what happened.

## 0. Task identifier

**Date:** (fill in; photos taken during the Proxmox build in Aug-Sep 2026)
**Task/lab name:** Proxmox host and everything behind it unreachable, traced to a physical link fault
**Related project:** Termless Lab: Proxmox host uplink
**Time spent:** (fill in)

---

## 1. What was I trying to do?

Reach the internet and the home gateway from the Proxmox host so the lab (OPNsense WAN, tailscale, updates) would work.

---

## 2. What did I actually do?

```
ping -c 4 8.8.8.8            # From 192.168.0.100: Destination Host Unreachable
ping -c 4 192.168.0.1        # same, plus "sendmsg: No route to host"
ip link show nic0            # <NO-CARRIER,...> state DOWN
cat /etc/network/interfaces  # vmbr0 bridges nic0; vmbr1 has no physical port
```

Then: (fill in what you checked or changed, for example reseated or replaced the cable, tried another switch port, confirmed the link light).

### Evidence (screenshots)

![Proxmox console: pings to the gateway fail](../images/proxmox/host-ping-gateway-unreachable.jpg){ width="760" }
*Figure: from the Proxmox host (192.168.0.100), pings to 8.8.8.8 and 192.168.0.1 fail with "Destination Host Unreachable" and "No route to host".*

![Proxmox console: nic0 shows NO-CARRIER](../images/proxmox/nic0-no-carrier.jpg){ width="760" }
*Figure: `ip link show nic0` reports `NO-CARRIER ... state DOWN`, meaning the NIC sees no link at all. (The `tailscale up` command above it was also stopped.)*

![Proxmox console: interface list and interfaces file](../images/proxmox/console-ip-a-and-interfaces-file.jpg){ width="760" }
*Figure: `vmbr0` is a static bridge on `nic0` (192.168.0.100/24, gateway 192.168.0.1). `vmbr1` has `bridge-ports none` and is VLAN-aware.*

---

## 3. What broke — on purpose or not?

**Broke on purpose? (Y/N):** N

**What was the failure signature?** Every ping from the host failed with "Destination Host Unreachable" coming from the host's own address, and `ip link` showed `NO-CARRIER` on the physical NIC.

**How did I diagnose it?** Layer by layer: ping the internet, ping the gateway, then look at the link itself. A failed ping *from your own address* means ARP never got an answer, so the fault is at layer 1 or 2. `ip link show nic0` then showed there was no carrier, which points at the cable, port or far-end device and away from any software config.

**Root cause:** A physical link fault (per earlier notes: a cable problem). `(fill in: which cable or port, and how you confirmed)`

**Fix:** `(fill in)`

---

## 4. What would I do differently next time?

- Check `ip -br link` (or the NIC light) **first** whenever pings fail from the host's own address, before touching any config.
- Keep a spare known-good patch cable at the rack.
- Set up monitoring that alerts on link-down so an outage like this is noticed, not discovered.

---

## 5. Real-world context

Named public incident: **not found yet.**

**Link:** (to find)
**Connection:** Physical-layer faults are a classic cause of "the network is down" tickets that get chased in software for hours.

---

## 6. Explain it to a junior colleague

When the network is down, don't start with settings. Start at the bottom: is there a link? `NO-CARRIER` means the network card isn't detecting anything on the other end of the cable, so nothing above it (IP address, DNS, firewall) can work. Check cable, port and switch first, then work upward.

---

## 7. Variation test (do this on a later pass, not required same-day)

**Variable changed:** (proposed, not yet done) Unplug the cable for 30 seconds on purpose and note which symptoms appear on the host, on OPNsense and on the VMs, then compare with this incident.
**Result:** (pending)

---

## 8. Tags

`#layer-1` `#NO-CARRIER` `#physical-fault` `#layered-diagnosis` `#ARP-failure` `#Proxmox-bridge` `#destination-host-unreachable`
