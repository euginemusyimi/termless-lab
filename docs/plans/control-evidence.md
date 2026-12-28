# Plan: eight security controls, each with evidence from my lab

This plan takes eight common control areas and, for each one, states what I will check, where it lives in my lab, how I will test it, and what evidence I will keep. Most of the lab pieces already exist or are planned elsewhere, so this page links to them and fills the gaps. Each result is written up with the [evidence record template](../reference/evidence-record-template.md).

Status: 🔲 planned unless stated. The two review scripts are built and tested on sample data only; I have not run them against my real directory or cloud accounts.

## What I built

- [`access_recert.py`](../scripts/review/access_recert.py) compares an HR status list, a directory account export and a role-to-group rule list. It flags leavers whose accounts are still enabled, accounts with no HR record, members of groups their department should not have (a mover check), stale accounts, privileged group members that need a named owner, and joiners with no account. It only reads exports.
- [`config_review.py`](../scripts/review/config_review.py) reads exported JSON for AWS policies and security groups and Azure network security group rules, and flags wildcard permissions, public principals, and SSH, RDP or all-ports rules open to the internet. It is a first-pass checker: it misses conditions and other layers, and a person still reads every finding.
- Both have 9 unit tests (`python3 -m unittest test_review` in that folder) using deliberately flawed sample files with fictional users and documentation IP addresses.

## 1. Identity and access

| Control | My lab | Test and evidence | Status |
|---|---|---|---|
| Sign-in uses MFA and conditional rules | Entra tenant, Conditional Access in report-only then enforced ([endpoint plan](endpoint-management-mdm.md)) | Sign-in log showing the policy applied; a test user blocked | 🔲 |
| Single sign-on | One app that supports SAML or OIDC with Entra as the identity provider | Sign in to the app with no separate password; sign-in log entry | 🔲 |
| Least privilege | AD groups (role groups nested into permission groups), Proxmox read-only token ([AI plan](ai-in-the-lab.md)), Azure Reader role | A test account that can read but not change, with the failed change shown | 🔲 |
| Joiner, mover, leaver | The AD build script and sample users; `access_recert.py` | Create, move and disable a test user; run the script before and after; show the finding appear and clear | 🔲 |
| Access recertification | A quarterly review of group membership from a directory export | The export, the script output, a decision on every line, and the changes made | 🔲 |

Entra access reviews, the built-in tool for this, need a higher licence tier than basic conditional access. Microsoft's licensing page says access reviews need Entra ID Governance or an equivalent tier, and my Business Premium trial may not include it, so I will do the recertification with the script and my AD groups and check the licence before relying on the built-in tool.

Exporting the data (not run yet; I will check the property names on my domain controller first): `Get-ADUser -Filter * -Properties Enabled,LastLogonDate,MemberOf` for accounts, and `Get-ADGroupMember "Domain Admins"` for each privileged group.

## 2. Cloud configuration

Read configs from my Azure environment ([Azure plan](azure-security-operations.md)) and a small AWS test account ([cloud plan](cloud-backup-and-security-tools.md)): export IAM or role assignments, storage permissions and network rules to JSON, run `config_review.py`, and fix what is real. Then a deliberate fault: make a storage container public or open SSH to the world in a test resource group, confirm the checker and a cloud-native alert (CloudTrail or the Azure Activity log) both see it, and fix it. Evidence: the export, the finding, the activity-log entry for the change, the fix and a clean re-run. Google Cloud is optional later.

## 3. Logging and monitoring

"We have alerting" is only evidence when I can show five things for one alert: the detection rule, a test event I caused, the alert firing, who or what was notified, and the ticket or incident record that followed. I will do this for failed SSH logins in my [Azure and Sentinel work](azure-security-operations.md) and failed Windows logons in the [security drills](security-drills.md).

Retention is a decision I write down, not a default. Defaults are short: AWS CloudTrail's Event history covers 90 days of management events; the Azure Activity log is kept 90 days; and Microsoft Entra keeps audit and sign-in logs for 7 days on the Free tier and 30 days on P1 or P2, and logs not exported before then cannot be recovered. For anything I want to keep longer I send logs to a workspace or storage and record the period and why. My Azure template currently sets 30 days in Log Analytics; I will state the reason in the evidence record.

Logs are only useful when the clocks that stamp them agree. My evidence for time synchronisation is the domain controller's `w32tm /query /status` showing an external source, a client showing the domain controller as its source, and the firewall rule that lets the request through, with the Live View line that proves it. The first pass is written up in [Time for the domain controller](../debriefs/debrief-ntp-floating-rule-order.md). Status: DC01, one domain-joined client and the firewall's own time service verified on 15 Dec 2026. Not yet checked: the Wazuh server once it exists, and the Linux hosts.

## 4. Encryption

| Question | What I will show |
|---|---|
| In transit | A TLS scan of services I run (OPNsense GUI, Vaultwarden, any web service): versions offered, certificate expiry, and the result of disabling anything old. TLS 1.0 and 1.1 are deprecated (RFC 8996); I treat 1.2 as the floor and prefer 1.3. NIST announced on 19 November 2026 that it will revise SP 800-52 Rev. 2 and that the new revision will not generally allow TLS 1.0 or 1.1, so I will re-check the guidance when it publishes. |
| At rest | BitLocker on the Windows 11 VMs with the recovery key location recorded; encrypted backups (Proxmox Backup Server client-side encryption) with a tested restore |
| Hashing versus encryption | A short worked example: a salted password hash cannot be reversed and is for checking passwords; encryption is reversible with a key and is for data I need back. I will show which one each of my systems uses for passwords (AD, Vaultwarden) |
| Keys | A key inventory: what each key protects, where it is stored, who can use it, how it is rotated, and what happens if it is lost |

## 5. Vulnerability and patch management

- Scan cadence and a written patch window, using the Greenbone scan in the [security drills](security-drills.md).
- A severity policy I write and justify. CVSS version 4.0 is the current version, and its Base, Threat, Environmental and Supplemental metric groups let me adjust a score with exploit maturity and my own context. I will check each finding against CISA's Known Exploited Vulnerabilities catalog and an exploitation-probability score before ranking it, instead of using the base score alone. For reference, PCI DSS says critical security patches must be installed within one month of release; I will read the standard for the exact wording on high-severity items.
- Judging a report: take the five highest findings from my own scan, re-score each with the CVSS calculator using my environment (is it reachable from another VLAN? is there a firewall rule in front?), and write down where I disagree with the tool and why.
- Evidence: scan before and after, the exceptions list, and the time from finding to fix.

## 6. Change management and software delivery

My site is built and published from a repository, so I can practise the control on it: changes go through a branch and a pull request, the strict documentation build is a required check, and merging to the main branch needs both. With one person, separation of duties is not possible, so I will say so and document the compensating control (the required build, a waiting period before publishing, and a written review checklist) instead of pretending. For the lab, each firewall or AD change gets a [change record](../reference/change-record-template.md) with risk, test plan and rollback, and I compare the change log to the firewall's actual config to look for changes that have no record.

## 7. Business continuity and disaster recovery

- Write the targets first: how long each system can be down (recovery time) and how much data I can lose (recovery point), then the backup schedule that meets them.
- Prove them: restore a deleted file and a whole VM from Proxmox Backup Server, and rebuild the firewall from an exported config, each timed ([MSP scenarios](small-business-identity.md)). The measured times replace the targets in the record.
- A backup that has never been restored counts as untested, and I will label it that way.

## 8. Data handling

My lab should hold no real personal data. The directory users are fictional, and I will write that down as the rule. I will then check it: a data inventory of what each system stores, a four-level classification (public, internal, confidential, restricted), a data flow diagram of where logs and screenshots go (including any cloud AI tool, see the [AI plan](ai-in-the-lab.md)), retention periods for logs, backups and evidence, and the Azure region I deploy to.

Privacy law basics I will keep straight: in Canada, PIPEDA requires an organization to report breaches of security safeguards that pose a real risk of significant harm to the Privacy Commissioner, to notify affected people, and to keep a record of every breach for 24 months. Under the GDPR, a controller must notify the supervisory authority within 72 hours of becoming aware of a breach. I will write one short breach-handling procedure and run it as a tabletop exercise using the [incident report template](../reference/incident-report-template.md). I am not giving legal advice; I check the current text before relying on any of this.

## Order

1. Run the two scripts on my real AD export and on one Azure export (read-only), and fix what is real.
2. Logging and alerting evidence (depends on the Azure and drill work).
3. Encryption scan and key inventory.
4. Backup restore timings (the longest task).
5. Change process on the repository.
6. Data inventory, classification and breach exercise.
7. Identity items that need the tenant (MFA, single sign-on) inside the trial window.

## What I will not claim yet

Nothing on this page has been run against my real environment. Each control gets a pass or fail only after the test is done, with evidence.

## Related

- Ticket and change records that hold the evidence: [service management](service-management.md).
- Short write-ups of failures, with the rules for verbatim output and one owned follow-up: [evidence write-up](../reference/evidence-writeup.md) and [short write-ups](../writeups/index.md).
- Device login control (RADIUS, TACACS+) and the lifecycle register as controls to evidence: [network operations](network-operations.md).
- Tamper-evident logs, model cards and risk screens for AI agents: [securing AI systems](ai-security.md#11-governance-paperwork).
- Intune compliance and endpoint policy results, plus the device report: [endpoint management plan](endpoint-management-mdm.md#reporting-on-managed-devices).
- Exit tests for each architecture phase: [enterprise architecture plan](enterprise-architecture.md).
