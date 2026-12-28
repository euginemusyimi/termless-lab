# Plan: a small-business identity setup

I want the lab to look like a small company's IT, not an empty forest with one test user. This page is the plan for Active Directory and a Microsoft cloud tenant. Nothing here is built yet unless it is marked ✅. I will move each item to a debrief when I finish it.

Legend: ✅ built · 🟡 in progress · 🔲 planned

## Part 1: Active Directory

Starting point: forest `TermlessSolution.local`, one domain controller (DC01), an `HQ` OU, three default GPOs plus `GPO-OpenVPN-Deploy`, and one domain-joined Windows 11 client.

| # | What | Why | Status |
|---|---|---|---|
| 1 | OU design under `HQ`: Users per department, Computers (Workstations, Laptops), Servers, Groups, Admins, ServiceAccounts, Disabled | GPOs and delegation both depend on it | 🔲 script written, not yet run |
| 2 | 40 fictional users across six departments, with titles, managers, offices | A directory with realistic data to administer | 🔲 |
| 3 | AGDLP groups: people go in `GG-<Dept>`, those nest into `DL-FS-<Dept>-RW` / `-RO` | The standard least-privilege pattern for file shares | 🔲 |
| 4 | Helpdesk delegation: reset password and unlock, on the Users OUs only | Practise separating admin duties | 🔲 |
| 5 | Admin hygiene: separate admin accounts, stricter password policy for admins, Recycle Bin | Reduce the damage of one stolen password | 🔲 |
| 6 | Windows LAPS for local administrator passwords | Unique local admin password per machine | 🔲 |
| 7 | GPO baseline: screen lock, Defender and firewall on, drive maps by group, update schedule, central ADMX store | Settings pushed by policy, not by hand | 🟡 software-deploy GPO done; the rest to do |
| 8 | File server VM with department shares and access-based enumeration | Makes the groups mean something | 🔲 |
| 9 | Second domain controller; check replication with `repadmin` and `dcdiag` | Remove the single point of failure | 🔲 |
| 10 | AD Certificate Services for LDAPS; NPS as a RADIUS server | Certificates and AAA practice | 🔲 |
| 11 | Audit policy and key Event IDs (4624, 4625, 4720, 4728, 4740) forwarded to a log collector | Detection practice | 🔲 |
| 12 | Security assessment of my own domain with PingCastle, Purple Knight and BloodHound Community Edition | Find and fix real weaknesses | 🔲 |
| 13 | Backup and a timed restore, including restoring a deleted user from the Recycle Bin | Prove recovery works | 🔲 |
| 14 | Runbooks: onboarding, offboarding, password reset, account lockout | Make the work repeatable | 🔲 |

The structure script is in [`scripts/ad/`](../scripts/ad/New-TermlessAdStructure.ps1) with a [sample user list](../scripts/ad/users.sample.csv). It supports `-WhatIf`, skips anything that already exists, and asks for the starting password at run time instead of storing one. I have not run it yet. My order is: snapshot DC01, run with `-WhatIf`, read the output, run for real, then check the result in *Active Directory Users and Computers*.

!!! warning "Evaluation licence"
    DC01 runs a Windows Server evaluation. I will check the remaining days with `slmgr /dlv` and decide between rearm and a rebuild before it expires.

## Part 2: Microsoft cloud tenant (Entra ID, Microsoft 365, Azure)

Licensing terms for trials and developer tenants change, so I will read the current sign-up page before choosing a route. The preferred route is the Microsoft 365 Developer Program sandbox; if I am not eligible I will use a Business Premium trial or an Azure free account, and I will not leave a paid licence running.

| # | What | Status |
|---|---|---|
| 1 | Tenant with two emergency (break-glass) accounts, excluded from Conditional Access | 🔲 |
| 2 | Users and groups created in bulk with the Microsoft Graph PowerShell SDK; licences assigned by group | 🔲 |
| 3 | Hybrid identity: alternative UPN suffix in AD (a `.local` domain cannot be verified in Entra), then Entra Cloud Sync or Entra Connect Sync from DC01 | 🔲 |
| 4 | Exchange Online: shared mailboxes, distribution lists, a mail-flow rule, retention basics | 🔲 |
| 5 | Teams and SharePoint per department, permissions through the same groups | 🔲 |
| 6 | Intune: join the Windows 11 VMs, compliance policy, configuration profile, update ring, app deployment, remote wipe test. Details in the [endpoint management plan](endpoint-management-mdm.md) | 🔲 |
| 7 | Conditional Access: MFA for admins, block legacy authentication, report-only first, then enforce; provoke and read sign-in errors on purpose. See the [matrix](endpoint-management-mdm.md) | 🔲 |
| 8 | Secure Score, sign-in and audit logs | 🔲 |
| 9 | Azure basics: RBAC, tags, Azure Policy, a budget alert, a Log Analytics workspace | 🔲 |

Cost rules: a budget alert on every Azure subscription, VMs deallocated after each session, no managed VPN gateways (they bill by the hour).

## Tools I am adding

| Area | Tools |
|---|---|
| Windows administration | GPMC, DNS Manager, PowerShell, Graph PowerShell SDK |
| Network checks | ping, tracert, nslookup, dig, Nmap, Wireshark, Advanced IP Scanner |
| IP address management | NetBox or phpIPAM (loaded with my four VLANs) |
| Monitoring and logs | Zabbix or LibreNMS, Prometheus and Grafana, Graylog or Wazuh, Splunk Free |
| Backup | Proxmox Backup Server, Windows Server Backup, Veeam Community Edition |
| Support tooling | GLPI or osTicket for tickets, BookStack for runbooks, Vaultwarden or KeePassXC for secrets, MeshCentral or RustDesk for remote support |
| Automation | Git (in use), Ansible, Terraform or OpenTofu with the Proxmox provider |
- Planned breaks to write up (the write-up says they were planted): mis-scope a Group Policy security filter and recover, and restore a deleted OU from the AD Recycle Bin. Format: [evidence write-up](../reference/evidence-writeup.md).
- Non-human identities for agents and scripts: [securing AI systems](ai-security.md#6-identity-for-agents).
- Intune security policies, a second Autopilot path and device reporting: [endpoint management plan](endpoint-management-mdm.md#more-exercises-added-23-dec-none-done-yet).
- Second domain controller, AD sites and certificate services as design phases: [enterprise architecture plan](enterprise-architecture.md).
