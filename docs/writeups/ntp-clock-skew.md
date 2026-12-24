# Write-up: the domain controller's clock and a block above my time rule

**Date:** 10 to 15 Dec 2026, written 19 Dec 2026 (late: the pre-fix log lines were not saved)
**Broke on purpose:** N
**Long version:** [debrief](../debriefs/debrief-ntp-floating-rule-order.md)

## 1. What I built

An OPNsense firewall on Proxmox between four VLANs and a LAN, a Windows Server domain controller (`DC01`, `10.10.20.10`, the domain's time root) on SERVERS, and a domain-joined Windows 11 client on WORKSTATIONS. Inter-VLAN Floating block rules sit above per-VLAN pass rules.

## 2. Why I built it

Kerberos fails when two clocks differ by more than five minutes, and every log exercise in this lab needs timestamps that agree. I wanted the domain controller on correct time and the client following it, with the firewall allowing only the time traffic I intended.

## 3. What broke

`DC01` reported that no time data was available, its clock was about three hours out, and Live View showed UDP 123 from `10.10.20.10` blocked. Every pass rule I added for it changed nothing.

## 4. What hasn't broken

The WORKSTATIONS time rule had answered since 3 Nov, so the firewall's time service, the VLAN tag, the gateway address and the per-VLAN rule pattern were sound. That confined the fault to the SERVERS rules. DC01 itself was reachable throughout.

## 5. How I found it

I stopped adding rules and read what the firewall said about the blocked packet. The Live View label names the rule that fired. Then I exported the rules and read the `interface` column: a rule with an empty interface is Floating, a rule with one interface sits on that interface's tab, and Floating rules run before interface rules whatever their sequence. Every pass rule I had made for SERVERS carried `interface = opt2`, so it sat below the Floating block "Block SERVERS to other VLANs" and could never match first. The same label shows the block firing again on 16 Dec, on different traffic (the NetBird router), copied here as it appeared:

```
SERVERS  In  2026-12-16T01:57:43  UDP  10.10.20.50:51820  10.10.30.101:51820  block  Block SERVERS to other VLANs
```

The original DC01 rows were not saved. That reading of the rule model is inferred from my own export and screenshots and is not checked against the OPNsense documentation.

## 6. How I recovered

Cloned the working WORKSTATIONS Floating time rule, set the source to SERVERS network and the destination to *This Firewall*, left the Interface field empty and the sequence below the block. I also pointed `DC01` at external time and the client at the domain hierarchy. Verified on the client, 15 Dec:

```
Leap Indicator: 0(no warning)
Stratum: 3 (secondary reference - syncd by (S)NTP)
ReferenceId: 0x0A0A140A (source IP:  10.10.20.10)
Last Successful Sync Time: 12/15/2026 9:22:19 PM
Source: DC01.TermlessSolution.local
```

What is not yet proven: that the new SERVERS rule passed a packet. `DC01` stopped asking the firewall once it synced externally, so Live View never showed it firing. Probable fix, not confirmed. The Linux VM I am building for the log collector will ask the firewall for time, which is the next chance to see it.

**Follow-up action.** Export the rules and read the `interface` column and sequence before adding any firewall rule. Owner: me. Due: before the Wazuh agent rule is created (week of 21 Dec 2026).
