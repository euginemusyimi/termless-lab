# Incident report template

A short report for one alert or fault. One page is enough. I write it while the evidence is fresh and keep it next to the [debrief](debrief-template.md): the debrief is for what I learned, the report is for what happened and what I did about it.

## Template

**Title:** (one line, what happened)
**Date and times (with time zone):** detected / contained / resolved
**Severity:** Low / Medium / High, with the reason in one line
**Author:** me
**Status:** Open / Resolved / Monitoring

**1. Summary.** Two or three sentences a reader can stop after.

**2. The alert or first sign.** What fired or what I noticed, and from which tool.

**3. Evidence.** Facts only, each with its source and time: log lines, KQL result, scan output, screenshot. Redact public IPs, tenant IDs, user names and tokens before publishing.

**4. Timeline.** Time, event, source.

**5. Impact.** What was exposed or broken, for whom, and for how long. Say what I could not confirm.

**6. Cause.** The technical cause, separate from the trigger.

**7. Containment, fix and verification.** What I changed, and the test that proved it worked.

**8. Follow-up.** Changes to prevent it, detections to add, owner (me) and date.

## Worked example from my lab

This is a real fault from my lab, written in the report format. It is not a Sentinel alert; my Azure and Sentinel work is [planned](../plans/azure-security-operations.md), and I will add a report from a real Sentinel incident there.

**Title:** SERVERS VLAN could still reach the firewall admin GUI
**Date and times:** found 12 Oct 2026, fixed and verified 24 Oct 2026
**Severity:** Medium. The GUI is the most sensitive service on the network, but the lab is private and no one outside it could reach it.
**Status:** Resolved (reachability from WORKSTATIONS was still to confirm at the time of writing)

**1. Summary.** A rule meant to hide the OPNsense web GUI from the SERVERS VLAN was set to Pass instead of Block, so the GUI stayed reachable from that VLAN. Changing the Action to Block closed ports 80 and 443 while DNS stayed open.

**2. The first sign.** A baseline Nmap scan from a host on VLAN 20 against the firewall's SERVERS address showed ports 53, 80 and 443 open. A re-scan after I added the rule on 13 Oct showed no change.

**3. Evidence.**

| Source | Observation |
|---|---|
| Nmap, 12 Oct | 53, 80, 443 open |
| Nmap, 13 Oct | 80, 443 still open after the rule was added |
| Rule editor, 19 Oct | Floating rule, Quick on, Action Pass |
| Nmap, 24 Oct | 53 open, 80 and 443 filtered |

Details and screenshots are in the [debrief](../debriefs/debrief-opnsense-gui-exposure.md).

**4. Timeline.** 12 Oct baseline scan; 13 Oct re-scan, no change; 19 Oct rule inspected, Action found to be Pass; 24 Oct Action changed to Block, applied, re-scanned.

**5. Impact.** Any host on VLAN 20 could reach the login page of the firewall's GUI for about twelve days. I found no sign of misuse, but I did not review firewall logs for that period, so I cannot rule it out.

**6. Cause.** The rule's Action was Pass, and it was a Floating rule with Quick enabled, which is evaluated before interface rules. The trigger was my own configuration mistake, and I did not test the rule after saving it.

**7. Fix and verification.** Set Action to Block, kept Quick, applied the changes, and re-ran the focused scan: 80 and 443 filtered, 53 open.

**8. Follow-up.** Test every new rule with a scan in the same sitting; prefer interface rules over Floating rules; log the block rule so a denied attempt appears in Live View; review MGMT access next.

## Short eight-field record

For a fault I fixed myself, the [evidence write-up](evidence-writeup.md) has an eight-field record (symptom, when it started, who was and was not affected, cause, how I found it, recovery steps, verification, prevention) with three constraints: blameless wording, one follow-up with one owner and one date, and guesses marked as hypotheses.
