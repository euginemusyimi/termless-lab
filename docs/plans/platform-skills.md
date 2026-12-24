# Plan: automation, containers, web testing, storage and log triage

I compared three skill maps (cloud operations, systems administration and security engineering) with what my lab already does. Most items were already built, planned or tested in other plans. This page covers the gaps: reading logs with Python, checks that run on every commit, a load balancer, hardened containers, web application testing, infrastructure as code, scheduled jobs, RAID and a database.

Status: 🔲 planned unless stated. Two scripts are built and unit-tested on fictional data. Everything else is written but has not been run. I will record real runs in debriefs.

## Where each area already lives

| Area | Already in my lab | New here |
|---|---|---|
| Linux, SSH, Bash, permissions, services, packages | [Linux administration](linux-rhcsa-track.md), [segmentation check](../scripts/linux/segmentation-check.sh) | Scheduled run of the check (exercise 7) |
| Virtual networks, DNS | OPNsense VLANs and Unbound, AD DNS, [Azure VNet template](azure-security-operations.md) | Load balancer (exercise 3) |
| Compute, storage, databases | Proxmox VMs, Azure and AWS VMs ([cloud plan](cloud-backup-and-security-tools.md)) | RAID practice (8), database (9) |
| IAM, encryption, least privilege | [Eight controls with evidence](control-evidence.md) | None |
| Windows Server: AD, Group Policy, DNS and DHCP | `DC01`, [identity plan](small-business-identity.md), [AD script](../scripts/ad/New-TermlessAdStructure.ps1) | Optional Windows DHCP role (already listed in the identity plan) |
| Scripting | PowerShell AD script, Bash check, Python redaction and review scripts | Python log triage (1), Windows scheduled task (7) |
| Patching, hardening, backups | Control 5 and 7 in the [evidence plan](control-evidence.md), Proxmox Backup Server plan | None |
| Logs, monitoring, root cause | [Debriefs](../debriefs/index.md), [security drills](security-drills.md), Sentinel plan | Log triage script (1) |
| SIEM, threat detection, incident response | [Azure and Sentinel](azure-security-operations.md), [drills](security-drills.md), [incident report template](../reference/incident-report-template.md) | None |
| Nmap, firewalls, TCP/IP | Nmap scans that proved the GUI block ([debrief](../debriefs/debrief-opnsense-gui-exposure.md)) | None |
| Burp Suite, OWASP Top 10 | none | Web testing (5) |
| Zero trust | VLAN segmentation, NetBird access policies, Conditional Access plan | Written test list (10) |
| Containers | Vaultwarden draft ([plan](endpoint-defence-stack.md)) | Hardened containers and image scanning (4) |
| Terraform, CI/CD, git | Git and GitHub Pages publishing | Checks on every commit (2), OpenTofu (6) |
| Cost control | Azure budget alert and auto-shutdown in the [Azure plan](azure-security-operations.md) | None |

## 1. Log triage with Python

Built: [`log_triage.py`](../scripts/python/log_triage.py) reads Linux `sshd` lines (syslog or ISO timestamps) and a CSV of Windows logon events 4624 and 4625. It reports, per source address, a burst of failures, one address failing against many accounts, failures followed by a success, and a successful login from outside the lab ranges. It has 13 unit tests (`python3 -m unittest` in that folder) using fictional logs with documentation IP addresses. It is a triage helper: a finding tells me where to look in the raw log, and it can miss slow attacks spread across many addresses.

To do:

1. Run it on the real `auth.log` of my Ubuntu VMs and on a real export from `DC01`.
2. Trigger a known failure burst from my own client and confirm the script reports it.
3. Write down which findings were false alarms and adjust the thresholds.

Windows export (not run yet; it reads fields by name so it does not depend on field positions):

```powershell
Get-WinEvent -FilterHashtable @{LogName='Security'; Id=4624,4625; StartTime=(Get-Date).AddDays(-1)} |
  ForEach-Object {
    $d = @{}; ([xml]$_.ToXml()).Event.EventData.Data | ForEach-Object { $d[$_.Name] = $_.'#text' }
    [pscustomobject]@{ time=$_.TimeCreated.ToString('o'); event_id=$_.Id; user=$d['TargetUserName']; ip=$d['IpAddress']; logon_type=$d['LogonType'] }
  } | Export-Csv win-events.csv -NoTypeInformation
```

## 2. Checks that run on every commit

Built, not yet run on GitHub: [`ci.yml`](https://github.com/euginemusyimi/termless-lab/blob/main/.github/workflows/ci.yml) runs the script unit tests, a [sensitive-content scan](../scripts/ci/sensitive_scan.py), a parse check on every Compose file and the strict site build. It uses only GitHub's own actions, pinned to full commit SHAs, with read-only permissions. `dependabot.yml` proposes pin updates weekly.

Why pinned: in March 2026 attackers force-moved the version tags of a widely used third-party scanner action to malicious code, which exposed the secrets of pipelines that referenced those tags. A commit SHA cannot be moved the way a tag can. My publishing workflow (`pages.yml`) still uses version tags; I will pin it the same way and run a real publish to confirm before merging.

The scanner has 8 unit tests. It flags forbidden files (`.ovpn`, `config.xml`, keys, Terraform state, `.env`), private-key blocks and common token shapes, public IPv4 addresses, e-mail addresses and MAC addresses. It will not catch everything, so I still look at screenshots by eye. I also added state and variable files for infrastructure as code to `.gitignore`.

To do: open a pull request with a planted fake secret, confirm the check fails, then remove it.

## 3. A load balancer

Draft: [`lb-lab/`](../scripts/containers/lb-lab/compose.yaml) puts HAProxy in front of two identical web servers with health checks. `docker compose config` parses it. I have not run it, and I have not validated the HAProxy file with `haproxy -c`.

Test and evidence:

1. `curl` the balanced address ten times; replies alternate between `web1` and `web2`.
2. `docker compose stop web1`; the stats page shows it down after the health check fails, and every request is served by `web2` with no error.
3. Start it again; it rejoins after the check passes.
4. Capture the stats page and the HAProxy log lines.

Cloud counterpart, on paper first: Azure Load Balancer works at layer 4 (TCP and UDP) and Application Gateway at layer 7 (HTTP). Microsoft retired the Basic Load Balancer SKU on 30 September 2025, so the Standard SKU is the one to learn. A Standard load balancer costs money while it exists, so I will only build it inside a budgeted, short-lived resource group.

## 4. Hardened containers

The two Compose files use the same settings, so I can explain each one:

| Setting | Why |
|---|---|
| `read_only: true` with a `tmpfs` for `/tmp` | A compromised process cannot write to the image filesystem |
| `cap_drop: [ALL]` | The process starts with no Linux capabilities; the images used listen on port 8080, so none are needed |
| `no-new-privileges` | A process cannot gain more privilege than it started with |
| `mem_limit`, `pids_limit` | One container cannot starve the VM |
| Ports bound to `127.0.0.1` | Nothing is reachable from the network unless I choose |
| Non-root images (`nginx-unprivileged`) | The server does not run as root inside the container |

To do:

1. Run both stacks and confirm they start with these settings; loosen only what breaks and write down why.
2. Scan each image with a vulnerability scanner (Trivy or Grype). Download the scanner from its official release page, check its checksum and pin the version, rather than pulling it through a moving tag or action.
3. Record the highest-severity findings and decide, using exploitability and not only the score ([vulnerability policy](control-evidence.md)).
4. Pin images by digest once I have pulled them.

## 5. Web application testing

Target: [OWASP Juice Shop](../scripts/containers/juice-shop/compose.yaml), an intentionally insecure shop that the OWASP project describes as covering the whole OWASP Top 10. It is bound to the loopback address of a lab VM and I reach it through an SSH tunnel.

Tools: Burp Suite Community (proxy, Repeater, Decoder; its Intruder is throttled and it has no automated scanner) and ZAP, which is free, Apache-licensed and has an active scanner. The PortSwigger Web Security Academy labs are hosted by PortSwigger for this purpose, so they are a safe second target.

Rule: I only test things that are mine or that exist for practice. No scanning of anything else, ever.

Exercises:

1. Proxy the browser through Burp, log in, and read the requests and responses.
2. Find one issue in each of three categories of the current OWASP Top 10 (2025): Broken Access Control (A01), Injection (A05) and Authentication Failures (A07). For each, write the request, the response, the impact and the fix.
3. Run a ZAP baseline scan and compare what it finds with what I found by hand.
4. Write one finding in the [incident report template](../reference/incident-report-template.md) format, with severity and the fix a developer would make.

The full 2025 list, for reference: A01 Broken Access Control, A02 Security Misconfiguration, A03 Software Supply Chain Failures, A04 Cryptographic Failures, A05 Injection, A06 Insecure Design, A07 Authentication Failures, A08 Software or Data Integrity Failures, A09 Security Logging and Alerting Failures, A10 Mishandling of Exceptional Conditions.

## 6. Infrastructure as code with OpenTofu

Not started. Plan: rebuild the network part of the [Azure template](../scripts/azure/main.bicep) (resource group, VNet, subnets, one NSG per subnet) in OpenTofu, then compare the two. I picked OpenTofu over Terraform because it is released under the MPL 2.0 licence under the Linux Foundation, while Terraform moved to the Business Source License in 2023; for personal use either works, and the language and providers are compatible.

Steps: `init`, `plan` and read it line by line, `apply`, check in the portal, change one rule and watch `plan` show the drift, then `destroy`. State files can contain secrets, so they stay local and out of git (now in `.gitignore`). I will commit the dependency lock file but never the state or variable files. I will write the configuration from the provider documentation at the time and record the version I used.

## 7. Scheduled jobs

Built, verified for syntax only: [`lab-check.service` and `lab-check.timer`](../scripts/linux/systemd/lab-check.service) run the segmentation check nightly with `systemd` sandboxing options; `systemd-analyze verify` reports only that the script path is not present on this machine. Not installed on a VM yet.

To do: install on an Ubuntu VM, confirm `systemctl list-timers` shows the next run, break one expectation on purpose and confirm the service shows as failed.

Windows counterpart (not run): a nightly task through `Register-ScheduledTask` with `New-ScheduledTaskAction` and `New-ScheduledTaskTrigger`, running a small read-only PowerShell check as a service account. On a domain, a group managed service account avoids a stored password; I will try that on `DC01` after the AD build.

## 8. Storage and RAID, practised inside VMs

I do not want to risk the Proxmox host's disks for practice, so I will add small virtual disks to two throwaway VMs.

- Linux: create a RAID 1 array with `mdadm` on two virtual disks, put a filesystem on it, mark one disk failed, remove it, add a new one, watch the rebuild in `/proc/mdstat`, and confirm the data survived.
- Windows: a mirrored Storage Spaces volume, then the same failure and replacement.
- Record the rebuild time and the state of the array at each step.

On the Proxmox host, the Proxmox wiki page I read says ZFS is the supported software RAID technology and that `mdraid` is unsupported. Before I decide anything about the host, I will check how many disks it has and whether the installer offered a mirror. RAID protects against a disk failure and nothing else; it is not a backup, and deleting a file on a mirror deletes it on both disks.

## 9. A database, with a restore test

Not started. A PostgreSQL or MariaDB instance in a VM or container with:

1. An application role that can read and write one database but cannot create or drop anything.
2. Remote connections only from one subnet, with TLS required.
3. A scripted dump, a restore into a new database on a different VM, and a row-count comparison.
4. The restore timed, using the [evidence record template](../reference/evidence-record-template.md).

## 10. Zero trust as a test list

Not new infrastructure. I will write one page that lists the zero-trust ideas I can actually demonstrate and the test for each, based on NIST SP 800-207: no trust from network location alone (a host on WORKSTATIONS cannot reach SERVERS except where a rule says so, proved by the segmentation check), access decided per request and per identity (NetBird policy and Conditional Access), and every decision logged (firewall and sign-in logs). Where my lab cannot show a point, such as continuous device posture checks, the page will say so.

## What I will not claim yet

Nothing on this page has been run against my real lab or a real GitHub run except the unit tests and the parse checks stated above. I will not call an exercise done until a debrief shows the command, the output and what I changed.

## Related

- The Juice Shop image and the HAProxy lab are the first targets for a software bill of materials; see [risk, supply chain, automation and AI](risk-supply-chain-automation-ai.md#2-know-what-is-inside-the-software).
- Planned breaks to write up: destroy a VM on purpose, restore it from Proxmox Backup Server and time the restore; fill a disk and see whether the alert fired before I noticed. Format: [evidence write-up](../reference/evidence-writeup.md).
- Sandboxing an AI agent in a container: [securing AI systems](ai-security.md).
