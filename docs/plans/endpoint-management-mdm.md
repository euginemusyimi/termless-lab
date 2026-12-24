# Plan: endpoint management with Intune (MDM)

I want hands-on practice managing devices from a cloud tenant: enrolling them with Autopilot, targeting policy with dynamic groups, deploying apps, and using Conditional Access to allow or block access. This extends the [small-business identity plan](small-business-identity.md). Status: 🔲 planned; nothing here is built yet.

## Before I start a trial clock

Trials are time-limited and some convert to a paid subscription unless I cancel, so I prepare everything first:

- A Windows 11 VM left at the first-boot screen, with a virtual TPM and UEFI, on the WORKSTATIONS VLAN. Each VM needs a unique SMBIOS serial and UUID (Proxmox → VM → Options).
- The user list with a `department` value for each person, the same one I use for Active Directory.
- A plan for MFA, because the Intune admin portal requires it.
- A calendar reminder to cancel before the trial ends.

Licence route: the Microsoft 365 developer sandbox if I am eligible, otherwise a Business Premium trial (it includes Intune; I will confirm it includes Entra ID P1, which Autopilot and dynamic groups need). I will read the current sign-up pages first because terms change.

## Exercises

| # | Exercise | Status |
|---|---|---|
| 1 | Tenant, two emergency (break-glass) accounts excluded from Conditional Access, MFA for admins | 🔲 |
| 2 | Create users with the Microsoft Graph PowerShell SDK, including the `department` attribute | 🔲 |
| 3 | Dynamic user groups by department, for example `(user.department -eq "Sales")` | 🔲 |
| 4 | Turn on automatic Windows enrolment and allow Entra join | 🔲 |
| 5 | Autopilot: at the first-boot screen, open PowerShell and run `Install-Script -Name Get-WindowsAutopilotInfo -Force`, then `Get-WindowsAutopilotInfo -Online`. Give the device a group tag such as `Sales` | 🔲 |
| 6 | Dynamic device groups: all Autopilot devices `(device.devicePhysicalIDs -any (_ -startsWith "[ZTDid]"))` and one per group tag `(device.devicePhysicalIds -any (_ -eq "[OrderID]:Sales"))`; attach a deployment profile; reset the VM and walk through setup | 🔲 |
| 7 | Policy targeting: a compliance policy, a configuration profile and an update ring, each assigned to a group. Prove targeting by checking that a device outside the group gets nothing. Try an assignment filter as an alternative | 🔲 |
| 8 | App deployment: a Store app and a Win32 app packaged as `.intunewin` with a detection rule. Try Required, Available and Uninstall, and break the detection rule on purpose | 🔲 |
| 9 | Conditional Access, report-only first (below) | 🔲 |
| 10 | Wipe a device; make one non-compliant (turn Defender off) and watch the access block | 🔲 |

Autopilot manual registration is Microsoft's testing path. It is enough for a lab and not how a company would buy devices. I do cloud-only Entra join first and add hybrid join after the Entra sync from my domain controller.

## Conditional Access: block and allow

| Policy | Who | Decision |
|---|---|---|
| Admin MFA | Admin role group | Allow with MFA |
| Block legacy authentication | All users | Block |
| Managed devices only | Sales group | Allow only from a compliant device |
| Country allow-list | All users | Block outside the allowed location |

I switch each policy on in report-only mode, read the sign-in log and the What If tool, and only then enforce. The country policy has the highest lockout risk, so I enforce it last and keep the break-glass accounts excluded.

## Apple device management (Jamf) as concepts

I plan to go through Jamf's free 100 course and its training channel on YouTube and map each idea to Intune: smart groups to dynamic groups, configuration profiles to Intune profiles, policies and Self Service to required and available apps, automated enrolment to Autopilot. I do not have a Mac in the lab, and Apple's licence generally allows macOS VMs only on Apple hardware, so this stays concept study.

## Evidence I will publish

Group rules and membership, compliance results, the Conditional Access list, a sign-in log entry showing a block, and a debrief for each failed enrolment or detection rule.

## More exercises (added 23 Dec, none done yet)

The first ten exercises cover enrolment, targeting, apps and access. These add the security side of Intune and a second way to enrol. Status: 🔲 planned. Facts below come from Microsoft's documentation; I have not run any of it.

| # | Exercise | What I will check | Status |
|---|---|---|---|
| 11 | **Autopilot device preparation** as a second enrolment path. A device security group owned by the Intune Provisioning Client, a device preparation policy, and a Windows 11 VM that is **not** registered with classic Autopilot | [Microsoft's comparison](https://learn.microsoft.com/autopilot/device-preparation/compare) says device preparation needs no device registration and supports Entra join only (no hybrid join, no Autopilot Reset), and that it needs Windows 11 24H2 or later, or 23H2 or 22H2 with KB5035942 or later. I time both paths on a reset VM and record the difference | 🔲 |
| 12 | **Endpoint security policies**: a BitLocker policy (the VM has a virtual TPM), a Microsoft Defender Antivirus policy, a firewall policy and a Windows LAPS policy, each to a test group | Microsoft lists these under [Endpoint security](https://learn.microsoft.com/intune/device-security/). Evidence: `manage-bde -status`, `Get-MpPreference`, and the LAPS password retrieved from the portal | 🔲 |
| 13 | **Conflict test**: set the same setting two ways, once in a security baseline or configuration profile and once in an endpoint security policy | Microsoft says baselines, configuration profiles and endpoint security policies are treated as equal sources of settings, so conflicts are possible. I read the conflict report and write down which value won | 🔲 |
| 14 | **Security baseline** assigned to a test group, then compared with my domain's Group Policy settings | Record the settings that differ and which I would not accept without a reason | 🔲 |
| 15 | **Defender onboarding through Intune**: connect Intune to Defender, create an Endpoint detection and response policy (package type "Auto from connector"), then attack surface reduction rules in **audit** mode first | [Microsoft's onboarding steps](https://learn.microsoft.com/defender-endpoint/onboarding-endpoint-manager). Audit-mode results feed [endpoint defence](endpoint-defence-stack.md). Which licence covers this in my tenant is not checked yet | 🔲 |
| 16 | **Remediations** (detection script plus fix script on a schedule), and platform scripts as the fallback | [Microsoft's Remediations page](https://learn.microsoft.com/mem/analytics/proactive-remediations) lists Windows Enterprise or Education licences (for example E3 or E5) as the requirement. Whether a Business Premium trial qualifies is unclear in what I found: community answers disagree, so I check the portal's licence banner first and use platform scripts if it is greyed out | 🔲 |
| 17 | **Hybrid join** later, from my domain: Entra Connect sync, the Intune Connector for Active Directory, and a hybrid join Autopilot profile | Microsoft's own page says new devices should be cloud-native Entra join and that hybrid join for new devices [is not recommended](https://learn.microsoft.com/autopilot/windows-autopilot-hybrid). I do it to understand it, because plenty of existing domains need it, not because I would choose it new | 🔲 |

## Reporting on managed devices

[`intune_report.py`](../scripts/detect/intune_report.py) reads an exported device list and flags devices that are non-compliant, haven't checked in for more than 14 days (my own working value), unencrypted, below a minimum Windows build, or without an owner. It passes its seven tests on a made-up sample. The real export's column headers are **not checked**: the defaults match my sample and `--col key=Header` remaps them. First real use is on my own tenant's export, with the output and any wrong header recorded in a debrief.

## Planned breaks to write up

Planted, and the write-up says so: break a Win32 detection rule (exercise 8) and a conflicting policy (exercise 13). Format: [evidence write-up](../reference/evidence-writeup.md).

## Related

- Tenant, directory sync and break-glass accounts: [small-business identity](small-business-identity.md). Azure side of the same tenant: [Azure security operations](azure-security-operations.md).
- Defender, remote lock and wipe, and the detection this feeds: [endpoint defence](endpoint-defence-stack.md) and [detection and analysis](detection-and-analysis.md).
- Policy and compliance results as evidence: [control evidence](control-evidence.md).
- Device and agent identity rules for AI tools: [securing AI systems](ai-security.md#6-identity-for-agents).
