![Termless Solution logo](assets/logo.png){ .home-logo }

# Termless Lab

**My Proxmox + OPNsense homelab: what I built, what broke, and what I learned.**

I built this lab to learn systems and network administration by doing it: segmented VLANs, Active Directory, remote access without inbound ports, and the troubleshooting that came with each step. Every debrief is a real incident from my own build, with screenshots.

## Start here

- **[As-built record](as-built.md)**: what the lab is right now
- **[Debriefs](debriefs/index.md)**: incidents, root causes and lessons
- **[Design rationale](design-rationale.md)**: why the lab is built this way and where it is weak
- **[Runbook: host cannot reach its gateway](runbooks/gateway-unreachable.md)**: the layered checklist I use
- **[Concept map](concept-map.md)**: the ideas behind them, indexed by concept
- **[Roadmap](roadmap.md)**: what is built, in progress and planned
- **[Screenshot guide](reference/screenshots.md)**: how evidence is captured and redacted

## Highlights

- Segmented network (MGMT / SERVERS / WORKSTATIONS / DMZ) on OPNsense with Kea DHCP
- Windows Server AD domain controller, a domain-joined client, GPOs
- Remote access design with NetBird after my ISP blocked inbound WireGuard
- Nmap scans to check what the firewall rules actually expose (and finding my "block" rule was a Pass rule)

*Lab only. It holds no client data or production systems. No credentials are published here.*
