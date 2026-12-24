# Plan: endpoint protection, device management and a password manager

I want to see three controls work together on my own lab: detecting and containing a bad endpoint (EDR), controlling a device from the cloud (MDM), and handling shared credentials (a password manager). Intune and a lot of the device-management steps are already planned in the [endpoint management plan](endpoint-management-mdm.md), and the EICAR detection test is already in [security drill 5](security-drills.md). This page adds the pieces that are missing and ties all three into one exercise.

Status: 🔲 planned. Nothing here has been run, and the Vaultwarden files are drafts.

| Layer | What I will use | Already planned | New here |
|---|---|---|---|
| EDR | Microsoft Defender for Endpoint (or Defender for Business, depending on the trial licence) and Wazuh | Wazuh in the [security drills](security-drills.md); EICAR test | Onboarding, an alert in the Defender portal, the isolate-device action |
| MDM | Microsoft Intune | [Endpoint management plan](endpoint-management-mdm.md) | Remote lock, retire and wipe on a throwaway device only |
| Passwords | Vaultwarden (self-hosted) | none | Build, HTTPS, organization, policies, audit log |

## Machines and rules

- I keep the domain-joined Windows 11 client for domain and Group Policy work. For the destructive tests I add a separate **cloud-joined Windows 11 VM** (Entra joined, not in my domain), so a wipe or a lock cannot hurt the machine my AD exercises depend on. I snapshot it before every test.
- The firewall is OPNsense and the domain controller is Windows Server 2025, as in the [as-built record](../as-built.md).
- Before I start any trial clock I prepare everything first, as in the endpoint management plan.

## Layer 1: EDR

1. Onboard the cloud-joined VM to Defender. The onboarding package is generated in the Defender portal and contains my tenant's identifiers, so I download it myself and never paste it anywhere.
2. Run the EICAR test from the drills. EICAR is an antivirus test string; Defender should quarantine the file and raise an alert, and I record the alert, the time and what it shows.
3. Look for **Isolate device** in the portal and use it on the VM. Microsoft's documentation says an isolated device keeps a communication channel to the Defender service, so I expect my other traffic to stop but not the service. Whether isolation appears depends on which Defender plan my trial licence gives me, so I will check.
4. Release the isolation and confirm network access returns.
5. Compare with Wazuh on the domain client: what each tool recorded for the same event.

Detection and isolation are separate things. EICAR triggers a detection and a quarantine; it does not isolate a device by itself, so I will not describe the isolation as automatic.

## Layer 2: MDM

Intune is steps 1 to 10 of the endpoint management plan. The additions here:

- Compliance policy: BitLocker on and Defender active. Test by turning Defender off and watching the device go non-compliant, then what access it loses.
- A configuration policy that restricts removable storage, verified on the VM.
- Remote actions from the Intune admin center: **Remote lock**, **Retire** and **Wipe**. Microsoft's documentation says Retire, Wipe and Delete take precedence over other pending actions, and the device has to be online and check in for any action to run. I will time how long each one actually takes and write the real number down.
- I do the **wipe** only on the throwaway VM, after a snapshot.

## Layer 3: password manager

I will use **Vaultwarden**, an unofficial, community-built server that works with the official Bitwarden clients. It is not made or supported by Bitwarden. The official self-hosted server is a heavier install that needs more memory, so Vaultwarden is the practical choice for a lab.

What I need to get right:

- **HTTPS is required.** The web vault will not work over plain HTTP because browsers block the cryptography it uses outside a secure context. The draft [`compose.yaml`](../scripts/vaultwarden/compose.yaml) puts Caddy in front with a certificate from its own local authority, and clients must trust that root certificate (I will push it by Group Policy). A name for the vault goes in my domain controller's DNS.
- **Sign-up closed, invitations only.** Accounts are created by invitation.
- **Organization and a collection** for lab service credentials (not for administrator accounts). Policies on master password strength and two-step login. I will check which policies this server supports before relying on them.
- **Audit trail:** Vaultwarden has an organization event log that has to be switched on; the compose file sets it.
- **Back up the data folder** and test a restore, since it holds the whole vault.

Two corrections to common advice:

1. Active Directory does not give users single sign-on to Bitwarden through LDAP. Bitwarden's Directory Connector only syncs users and groups from a directory into an organization; Bitwarden says it does not let users log in with their LDAP credentials, and login with SSO needs an Enterprise plan. My users will sign in with their vault master password.
2. I will not store domain administrator or break-glass credentials in a vault that ordinary users can reach, and I will not share an administrator password with a standard user to "test sharing". Test sharing with a throwaway credential.

## The exercise that ties them together

A scenario written as an [incident report](../reference/incident-report-template.md): a user reports a lost laptop (the cloud-joined VM).

1. **Account first:** disable or reset the user's account and revoke their sessions in Entra, so a stolen device cannot keep signing in.
2. **Device:** remote lock from Intune; if the device is online and I accept the data loss, retire or wipe it. Rotate the BitLocker recovery key.
3. **EDR:** read the device timeline in Defender for the last activity. It shows when the device was last seen and its last IP address, not a physical location, so I will report that limit.
4. **Credentials:** list what that user could open in the vault, change those items, and remove the user from the organization.
5. **Write-up:** timeline, evidence, impact, what I could not confirm, follow-ups.

## What I will not claim yet

Everything above is a plan. I will publish each result only when I have the screenshot or output, with tenant IDs, device IDs, public IPs and usernames redacted.

## Related

- Feeding Greenbone results through exploit-likelihood and known-exploited data to decide what to fix first: [risk, supply chain, automation and AI](risk-supply-chain-automation-ai.md#1-fix-first-what-matters-most).
- Process-event checks for built-in tool abuse: [detection and analysis](detection-and-analysis.md#5-built-in-tool-abuse).
- Onboarding to Defender and attack surface reduction audit mode through Intune policy: [endpoint management plan](endpoint-management-mdm.md#more-exercises-added-23-dec-none-done-yet).
