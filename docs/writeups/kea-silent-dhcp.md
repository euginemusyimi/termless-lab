# Write-up: Kea DHCP reporting healthy while serving nothing

**Date:** incident date not recorded; written 19 Dec 2026 from my notes and the [debrief](../debriefs/debrief-dnsmasq-kea-port-conflict.md)
**Broke on purpose:** N
**Long version:** [debrief](../debriefs/debrief-dnsmasq-kea-port-conflict.md)

## 1. What I built

A segmented OPNsense router on Proxmox: four VLANs (MGMT `10.10.10.0/24`, SERVERS `10.10.20.0/24`, WORKSTATIONS `10.10.30.0/24`, DMZ `10.10.40.0/24`), Kea DHCPv4 scoped per VLAN, inter-VLAN firewall rules, and Unbound for DNS.

## 2. Why I built it

Flat networks are the default in small environments and the first thing a segmentation test punishes. I wanted a design I had made and could defend, and a place to break DHCP, DNS and firewall rules without touching anything that matters.

## 3. What broke

After rebuilding OPNsense following a kernel panic, no client on any VLAN received a lease. There was no error anywhere: `configctl kea status` reported the service running with a valid process ID. The only symptom was clients falling back to link-local addresses.

## 4. What hasn't broken

Static addressing worked throughout. A client given a static address on MGMT reached the gateway and routed out, using the `temp-static` and `mgmt-static` connection profiles while I debugged. That showed the Proxmox bridge, the VLAN tag, the OPNsense interface and the per-VLAN rules were sound, and confined the fault to the DHCP layer. SERVERS had also been confirmed working before the reinstall, so the design was never in question.

## 5. How I found it

I stopped trusting the status command and asked the system who owned the socket:

```
configctl kea status      # running, process ID present: looked fine
sockstat -4 -p 67         # dnsmasq owns *:67, not Kea
```

The exact output was not saved, only the commands and what they showed. The question was never whether Kea was alive but who owned port 67: the reinstall had left legacy dnsmasq enabled beside Kea, whichever bound the port first won, and the other kept running as an inert process. Kea's own "Firewall rules" checkbox was a red herring, because it only lets the DHCP protocol through the firewall.

## 6. How I recovered

Disabled dnsmasq (Services, Dnsmasq DNS and DHCP, General, untick Enable, Apply) after confirming Unbound was enabled on its own, because on this build one switch governs dnsmasq's DNS and DHCP together. Then:

```
configctl dnsmasq restart
configctl kea restart
sockstat -4 -p 67         # Kea now owns *:67
tail -f /var/log/kea/latest.log
```

Verified by reconnecting the Ubuntu client (`sudo nmcli device connect ens18`) with the Kea log tailing and watching the full DISCOVER, OFFER, REQUEST and ACK exchange land with a lease inside the pool, then a routed ping out of MGMT and WORKSTATIONS.

**Follow-up action.** Add `sockstat -4 -p 67` and a dnsmasq status check to the post-reinstall checklist. Owner: me. Due: before the next OPNsense rebuild.
