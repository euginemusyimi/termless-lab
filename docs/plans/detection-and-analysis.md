# Plan: detection and analysis

How I will spot, investigate and report malicious activity in the lab, and the small tools I wrote to practise it. Most of the telemetry sources already exist in my other plans (Wazuh logs, firewall logs, Sentinel, the incident report template). This page adds the missing pieces: reading network traffic with Suricata and Zeek, handling indicators safely, catching built-in-tool abuse, account attacks, look-alike domains and phishing mail, drift from a baseline, and measuring response.

Status: 🔲 planned unless stated. Eight scripts are built and unit-tested on made-up data: [`ioc_tool.py`](../scripts/detect/ioc_tool.py), [`typosquat.py`](../scripts/detect/typosquat.py), [`lolbin_check.py`](../scripts/detect/lolbin_check.py), [`impossible_travel.py`](../scripts/detect/impossible_travel.py), [`eml_triage.py`](../scripts/detect/eml_triage.py), [`drift_check.py`](../scripts/detect/drift_check.py), [`vt_lookup.py`](../scripts/detect/vt_lookup.py) and [`incident_metrics.py`](../scripts/detect/incident_metrics.py). I have not run any of them on real lab data yet, and `vt_lookup.py` has only talked to a fake local server, never to VirusTotal. The Windows export snippets below are untested.

All samples use documentation addresses (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`) and `example.org` names.

## What is covered where

| Topic | Where it lives |
|---|---|
| Log collection, retention, time sync | Wazuh in the [endpoint defence stack](endpoint-defence-stack.md), the time fix in the [debriefs](../debriefs/index.md), Sentinel in [Azure operations](azure-security-operations.md) |
| Hardening, containers, cloud-native | [Platform skills](platform-skills.md), [Linux track](linux-rhcsa-track.md) |
| Scanning and vulnerability handling | Greenbone in the [endpoint defence stack](endpoint-defence-stack.md) |
| Incident response | [Security drills](security-drills.md) and the [incident report template](../reference/incident-report-template.md) |
| **This page** | Items 1 to 12 below |

## 1. Network detection: Suricata

Suricata runs on OPNsense under Services → Intrusion Detection → Administration. I will start in IDS mode, which only raises alerts, and read them for a week before I consider blocking anything.

1. Enable it on the parent interface, not on VLAN sub-interfaces. If I later want IPS mode (blocking), OPNsense needs a network card driver it supports for that mode, hardware offloading disabled, and VLAN hardware filtering disabled. I will read the current OPNsense IPS documentation before trying it, because virtual network cards may not qualify.
2. Download the free ET Open ruleset and enable a small set of categories, not everything. Too many rules produces noise I stop reading.
3. Trigger something on purpose from a lab client: the EICAR test string over plain HTTP, and a port scan with `nmap` against a lab server. Both should alert.
4. Record each alert I investigate in a short table: time, rule, source, destination, what I checked, verdict. A false positive I explain is worth as much as a true positive.

Done when: three alerts I triggered on purpose appear, and I have written one false positive up.

## 2. Network analysis: Wireshark and Zeek

Wireshark answers "what happened in these packets". Zeek answers "what did every connection, DNS lookup and file transfer look like", as log files I can search.

1. Take a capture from a lab client (`tcpdump -i <interface> -w lab.pcap` on a Linux host, or Wireshark on Windows). Never commit a real capture; the repo ignores `*.pcap` except the made-up sample.
2. Run my [`pcap_summary.py`](../scripts/network/pcap_summary.py) first to see the obvious failures.
3. Run Zeek offline on the same file: `zeek -r lab.pcap`. It writes `conn.log`, `dns.log`, `http.log` and others to the current directory, so I run it in a fresh empty folder.
4. Find three things with Zeek logs: the longest connection, the busiest DNS name, and any connection to a port I did not expect.
5. Practise Wireshark display filters: `dns`, `tcp.flags.syn == 1 && tcp.flags.ack == 0`, `http.request`, `ip.addr == 10.10.20.10`.

## 3. Indicators and safe handling

[`ioc_tool.py`](../scripts/detect/ioc_tool.py) pulls IP addresses, domains, URLs, e-mail addresses, hashes and CVE ids out of text, defangs them (`hxxp://evil[.]example[.]com`) so nobody clicks by accident, and decodes the base64 in a PowerShell `-EncodedCommand`. It also hashes files. It makes no network calls.

CyberChef is the interactive companion for one-off decoding: base64, hex, XOR, URL decoding. I will use the copy hosted on my own machine rather than paste anything sensitive into a website.

Rules I follow:

- Defang indicators in every note and ticket.
- Never open a suspicious link or file on a machine I care about. Expand shortened links with a tool that does not visit them.
- Look up a hash, never upload a file.

## 4. VirusTotal, hash only

[`vt_lookup.py`](../scripts/detect/vt_lookup.py) looks up hashes with the free API key. The free API allows 4 requests a minute and 500 a day and is for non-commercial use, so the script waits 16 seconds between lookups. It refuses plain HTTP, wants a key file readable only by me, and never prints the key.

Two facts to keep straight when I read results: "not found" means VirusTotal has never seen the hash, which is not a clean verdict; and a low detection count on a brand new file settles nothing.

## 5. Built-in tool abuse

Attackers often use tools already on Windows so that no malware file is needed. [`lolbin_check.py`](../scripts/detect/lolbin_check.py) reads a CSV of process-creation events and flags patterns such as `certutil -urlcache`, `mshta` loading a URL, `regsvr32 /i:http`, `bitsadmin /transfer`, encoded PowerShell, `vssadmin delete shadows`, and Office applications starting a shell. The [LOLBAS project](https://lolbas-project.github.io/) catalogues these tools; I will use it to extend the rule list.

To produce the CSV I need process-creation events with command lines. Two sources:

- Sysmon event 1, which I would install on `WS01` and send through the Wazuh agent.
- Security event 4688 with the audit setting "Include command line in process creation events" turned on in Group Policy.

An untested export from the Security log:

```powershell
# UNTESTED. Run in an elevated PowerShell on the machine whose log I want to read.
Get-WinEvent -FilterHashtable @{LogName='Security'; Id=4688} -MaxEvents 500 |
  ForEach-Object {
    $x = [xml]$_.ToXml()
    $d = @{}; $x.Event.EventData.Data | ForEach-Object { $d[$_.Name] = $_.'#text' }
    [pscustomobject]@{
      time = $_.TimeCreated.ToUniversalTime().ToString('o'); host = $_.MachineName; user = $d['SubjectUserName']
      parent_image = $d['ParentProcessName']; image = $d['NewProcessName']; command_line = $d['CommandLine']
    }
  } | Export-Csv process-events.csv -NoTypeInformation
```

Exercise: on a lab client, run `certutil -urlcache -f http://<lab web server>/test.txt test.txt` against my own web server, export the events, and confirm the checker flags it. Then run `certutil -hashfile` and confirm it does not.

## 6. Account attacks

Indicators of account compromise: sign-ins from two distant places too close in time, sign-ins from countries I never visit, a new mailbox rule that forwards or deletes mail, and a burst of failed sign-ins followed by a success. My earlier [`log_triage.py`](../scripts/python/log_triage.py) covers the failed-then-successful pattern.

[`impossible_travel.py`](../scripts/detect/impossible_travel.py) works on a CSV of successful sign-ins. It compares each user's consecutive sign-ins and flags a pair when the distance is at least 100 km and the implied speed is above 800 km/h. Both limits can be changed. It does not guess: a location it cannot place is counted and skipped. VPNs, proxies and wrong geolocation cause false alarms, so a finding means "ask the account owner".

Microsoft Entra ID Protection has its own impossible-travel detection, but it needs Entra ID P2, so I will check what my tenant actually has before I count on it. Sign-in logs are kept 7 days on the free tier and 30 days with P1 or P2, so I export them regularly if I want a longer history.

Business e-mail compromise: once the Microsoft 365 test tenant exists, I will check inbox rules and forwarding on a test mailbox after a simulated compromise, and write up what the audit log shows.

## 7. Phishing and look-alike domains

[`eml_triage.py`](../scripts/detect/eml_triage.py) reads a saved `.eml` file and never opens a link. It reports mismatched From, Reply-To and Return-Path addresses, display-name tricks, the SPF, DKIM and DMARC results the receiving server recorded, links (shorteners, raw IP addresses, `xn--` names, and link text that shows one site while pointing to another), and risky or double-extension attachments with their SHA-256.

[`typosquat.py`](../scripts/detect/typosquat.py) generates look-alikes of a domain I own (missing letter, swapped letters, neighbouring key, `rn` for `m`, `0` for `o`, other top-level domains) and checks a list of observed domains against the ones I protect, including Cyrillic or Greek look-alike letters and internationalised (`xn--`) names.

Exercise: write three fake phishing messages myself in `.eml` form (one with a mismatched Reply-To, one with a deceptive link, one with a double-extension attachment), run the triage script, and write down what it caught and what it missed.

Case study to write up: a real phishing campaign from a public report, set out as a timeline (delivery, click, credential theft, use of the stolen account), with the control that would have broken each step.

## 8. Drift from a baseline

[`drift_check.py`](../scripts/detect/drift_check.py) compares now with a known-good state:

- Devices: an inventory of expected MAC addresses against DHCP leases or an ARP table. Flags unknown devices, two devices on one address, and a known device on a new address.
- Ports: two Nmap XML scans (`nmap -oX`). Flags new hosts, newly open ports and closed ports.
- Files: a SHA-256 manifest of a folder, then verification. Flags modified, new and missing files.

A manifest stored on the machine it describes proves little, because whoever changes the files can change the manifest. The script prints the manifest's own hash so I can keep that somewhere else.

Exercise: plug a throwaway VM with a made-up MAC into `WORKSTATIONS`, open a port on a test server, edit a file in a watched folder, and confirm all three are reported.

## 9. Real-world case: SolarWinds

A short write-up in my own words, using public sources (CISA, Mandiant/FireEye, SolarWinds):

- Attackers modified the build of the Orion network-management software, so signed updates carried a backdoor (named SUNBURST). The Orion releases from 2019.4 through 2020.2.1 HF1 were affected.
- It was found in December 2020 when FireEye investigated its own breach. Fewer than 18,000 of roughly 300,000 customers were thought to have installed the affected update, and only a small number were then chosen for follow-on activity.
- Lessons I will map to my lab: trusted software updates are an attack path (software bill of materials, build integrity, staged rollout); outbound connections from management servers should be limited to what they need (compare my SERVERS rules); and monitoring has to notice a trusted program behaving oddly.

## 10. Industrial systems, on paper

I have no industrial equipment, so this is a reading exercise, not a lab. Topics: why industrial networks prioritise availability over confidentiality; protocols that were designed without authentication (Modbus/TCP on port 502 is the standard example); the segmentation between business and control networks; and how guidance such as NIST SP 800-82 and MITRE ATT&CK for ICS organise threats. Output: a one-page note describing how I would segment a small plant network using the same VLAN-and-firewall pattern I already run, and what I would not be allowed to do (for example, active scanning of live controllers).

## 11. Zero trust and SASE, mapped to what I run

| Idea | What I already run | Gap |
|---|---|---|
| Verify every request, no trust from location | NetBird peers with an access policy | The policy is broader than it should be (on my list to narrow) |
| Least-privilege network access | Inter-VLAN firewall rules | MGMT isolation not finished |
| Device posture | Defender and Intune in the [endpoint plans](endpoint-management-mdm.md) | Tenant not set up yet |
| Secure access service edge (SASE) | none | Paper exercise: which of its parts (secure web gateway, cloud firewall, zero trust network access) my lab covers, and which it does not |

## 12. Measuring response

[`incident_metrics.py`](../scripts/detect/incident_metrics.py) reads a CSV of incidents (`id,severity,occurred,detected,contained,resolved`) and prints time to detect, contain and resolve, mean and median, by severity. It lists incidents with missing or out-of-order times instead of guessing. With a handful of incidents the numbers describe those incidents only; they are not a trend. I will fill the CSV from my [incident reports](../reference/incident-report-template.md) after each drill.

## Order of work

1. Run the eight tests (`python3 -m unittest` in `docs/scripts/detect`), then run each script once on its sample file.
2. Suricata in IDS mode with three planned alerts.
3. Capture, `pcap_summary.py`, then Zeek.
4. The Sysmon or 4688 export and the certutil exercise.
5. The three hand-made phishing messages.
6. The drift exercise.
7. The two written case studies and the two paper exercises.
8. Fill the incident CSV after the next security drill.

## Related

- Prioritising findings, SBOMs, automation, extended detection and AI: [risk, supply chain, automation and AI](risk-supply-chain-automation-ai.md).
- Capturing and decoding traffic for Zeek and Wireshark: [network projects](network-projects.md#4-decode-a-capture).
- Prompt-injection and agent-misuse detections: [securing AI systems](ai-security.md#10-watching-agents).
- A flagged-device report from an Intune export: [endpoint management plan](endpoint-management-mdm.md#reporting-on-managed-devices).
- Monitoring placement in the target design: [enterprise architecture plan](enterprise-architecture.md).
