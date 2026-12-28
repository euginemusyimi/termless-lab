# Plan: five security drills on my own lab

These are hands-on drills on the lab I already run: Windows Server 2025 (DC01), a domain-joined Windows 11 client, Ubuntu VMs, and OPNsense between the VLANs. I am not building a second isolated lab. Each drill produces evidence (a command output, an event, a screenshot) and a [debrief](../reference/debrief-template.md) or [incident report](../reference/incident-report-template.md).

Status: 🔲 planned. Nothing below has been run yet.

| # | Drill | What already exists | What is new |
|---|---|---|---|
| 1 | AD, Group Policy and a DNS fault | Domain, OUs, password and lockout policy, drive-mapping preference ([as-built](../as-built.md)) | Break DNS on the client on purpose and diagnose it |
| 2 | Kerberos and clock skew | A real clock offset on the Windows 11 client (open item in the as-built record) | Read tickets, then cause and fix a skew failure |
| 3 | Central log collection | Wazuh is planned in the [network labs](network-engineering-labs.md) | Failed logons on the client, found in the collector |
| 4 | Vulnerability scan and re-scan | Segmentation rules I can open temporarily and then close | Greenbone scan, fix, scan again |
| 5 | Malware-detection incident | Microsoft Defender on the client | EICAR test, report |

## Order

Fix the existing clock offset first (it is the real version of drill 2), then drill 1, then install the log collector for drill 3, then drill 5 using both, and drill 4 last because it needs the most memory and temporary firewall rules. Before any change on DC01 or the client I take a Proxmox snapshot.

## Drill 1: AD, Group Policy and a DNS fault

Done already: the domain, OUs, a password and lockout policy, a drive-mapping preference. Still to do: a deliberate DNS fault. I will not stop DNS on DC01, because that breaks the whole domain; I will point the client at a wrong DNS server instead.

1. Snapshot the client. Note `ipconfig /all`.
2. Set the client's DNS server to a public resolver.
3. Run `nslookup -type=SRV _ldap._tcp.dc._msdcs.TermlessSolution.local`, `nltest /dsgetdc:TermlessSolution.local` and `gpupdate /force`. I expect the first two to fail to find a domain controller; cached credentials may still let me sign in, which I will record.
4. Fix the DNS setting. Run `dcdiag /test:dns /v` on DC01 to confirm the DC side is healthy.
5. Write the debrief: what failed, what still worked, how I told a DNS fault from a firewall fault.

A note for the policy side: forced 90-day password expiry is an old habit. I will choose the policy deliberately and write down why, instead of copying a number.

## Drill 2: Kerberos and clock skew

Kerberos allows a limited clock difference between a client and a domain controller. The default maximum tolerance is 5 minutes. My Windows 11 client was measured about three hours off DC01's time source, which is far beyond that, so I will first find out why it still works and fix the time zone or time source.

Then the deliberate drill:

1. `klist` to list tickets; `klist purge` to clear them; open `\\DC01\<share>` and `klist` again to see a new service ticket.
2. Snapshot. Stop the time service (`net stop w32time`), move the clock forward about 10 minutes, `klist purge`, and open the share by name.
3. Record what happens. I will not assume which event appears. Candidates are Kerberos errors in the System log, a pre-authentication failure (4771) or ticket events (4768, 4769) on DC01; Windows may also fall back to NTLM, and that would be a finding in itself (check the authentication package in event 4624).
4. Fix: `net start w32time`, `w32tm /resync /rediscover`. Check `netdom query fsmo` to see which DC is the PDC emulator, since it is the time source for the domain, and confirm what it syncs from.

## Drill 3: Central log collection

I will use a Wazuh agent on the Windows client. Windows Event Forwarding only delivers to a Windows collector, so it cannot send to a Linux box; and Wazuh's Windows rules expect events collected by its own agent. By default the agent watches the System, Application and Security event channels.

1. Install the Wazuh server and the agent on the client. Design, from Wazuh's quickstart and architecture pages (read 16 Dec 2026, nothing built yet):

| Item | Plan |
|---|---|
| VM | Ubuntu Server 24.04 (listed as supported), 4 vCPU, 8 GiB RAM, 50 GB disk. That is the quickstart's recommendation for 1 to 25 agents and 90 days of alerts. I check free memory on the Proxmox host first, because the scanner in drill 4 needs RAM too |
| Network | SERVERS VLAN (20), a fixed address `10.10.20.60` (Kea reservation), time from the firewall, which also tests the SERVERS NTP rule from Linux |
| Install | The Wazuh installation assistant (`wazuh-install.sh -a`), copied from the current quickstart page because the version number in the URL changes. I use the stable release, not the 5.0 beta pages |
| Ports | Agents to the server on 1514/TCP (events) and 1515/TCP (enrolment); the dashboard on 443/TCP; the server API on 55000/TCP is not opened to clients |
| Firewall | WORKSTATIONS to the server on 1514 and 1515 as a **Floating** rule with the Interface field empty and a sequence below the Floating block, because an interface-tab rule would lose to that block (the lesson from the [time debrief](../debriefs/debrief-ntp-floating-rule-order.md)). SERVERS hosts such as DC01 are on the same subnet and need no rule |
| Agent | Installed from the command the dashboard generates, so its version matches the server. Added to DC01 after the client works |
| Secrets | The generated admin passwords go in Vaultwarden. They never go in the repository or in a chat with a hosted assistant |
2. Make five failed sign-in attempts on the client with a wrong password (for example `runas /user:TERMLESS\fakeuser cmd`).
3. Confirm event 4625 in Event Viewer (Security log), then find it in the Wazuh dashboard.
4. Filter on the client with `Get-WinEvent -FilterHashtable @{LogName='Security'; Id=4625}` and write a regex only after I have seen the real log format on the collector.
5. Write a short report on what the events say: account, source, logon type, failure reason.

PowerShell logging is a different drill: script-block logging produces event 4104 in a different log, not failed logons.

## Drill 4: Vulnerability scan and re-scan

Greenbone Community Edition runs from Docker containers using Greenbone's compose file. A third-party tutorial gives 4 GB RAM as a minimum and 8 GB as comfortable, and 20 GB of disk, so I will give the scanner VM more than the 2 GB I use for small Ubuntu servers.

1. Build the scanner VM on the SERVERS or MGMT VLAN. Let the feed sync finish before scanning.
2. Add a temporary, logged OPNsense rule that allows only the scanner address to the target, and remove it after the scan. The existing block rules stay unchanged.
3. Scan the client unauthenticated, then with a dedicated scan account (a credentialed scan finds missing patches; Greenbone documents the settings a Windows target needs). Note which findings are real and which are noise.
4. Choose three findings and fix them. A fully patched Windows 11 may have few; if so I will also scan the Ubuntu VMs, and possibly one intentionally vulnerable VM kept on the DMZ VLAN only.
5. Re-scan and compare counts and severities. Remove the temporary rule and verify it is gone.

## Drill 5: Malware-detection incident

EICAR is an industry test string that antivirus software is designed to detect; it is not malware and not a phishing attack. Microsoft Defender Antivirus treats it as malware, so it is a safe way to generate a real detection.

1. Create the EICAR test file on the client and watch Defender react. I will leave Defender on.
2. Collect evidence: the Defender notification, Windows Defender Operational log events, and the same alert in Wazuh if the agent is forwarding it.
3. Walk the response in order: contain (block the client's VLAN at OPNsense or disconnect the VM NIC), eradicate (confirm quarantine, scan), recover (restore the file state, reconnect), and lessons.
4. Write it up with the [incident report template](../reference/incident-report-template.md). NIST published SP 800-61 Revision 3 in April 2025; it replaces the older revision and organizes incident response around the NIST Cybersecurity Framework 2.0, so I will name that as my reference and add a line mapping my steps to it.

## What I will not claim until it is done

Every claim on this page is a plan. I will publish a result only after I have the evidence, with IP addresses, MAC addresses and account names redacted where needed.

## Related

- Prioritising the drill 4 scan results: [risk, supply chain, automation and AI](risk-supply-chain-automation-ai.md#1-fix-first-what-matters-most).
- Automating first steps of a response (drill 5): [same plan, section 3](risk-supply-chain-automation-ai.md#3-automate-the-first-steps-of-a-response).
- Timing metrics for each drill: [`incident_metrics.py`](../scripts/detect/incident_metrics.py).
- Ticket and change records for drill work: [service management](service-management.md).
- Firewall rules and NTP groundwork the collector depends on: [network projects](network-projects.md) and the [time debrief](../debriefs/debrief-ntp-floating-rule-order.md). What reads the collector's output: [detection and analysis](detection-and-analysis.md).
- Each drill ends in a debrief or incident report; the fifteen-minute version is the [evidence write-up](../reference/evidence-writeup.md).
- Agent tool-call logs as a collector source: [securing AI systems](ai-security.md#10-watching-agents).
- Monitoring phase and zone layout: [enterprise architecture plan](enterprise-architecture.md).
