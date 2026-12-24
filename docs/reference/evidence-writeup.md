# Evidence write-up: six questions and an eight-field record

Two layers record a failure. The [debrief](debrief-template.md) is the long one: full command history, config diffs, what I would do differently. This page is the short one: six answers and an eight-field record, about fifteen minutes, written so a reader (or me in six months) can find the facts without reading everything. Screenshots, configs and command history are the appendix, not the write-up. Finished examples are in [short write-ups](../writeups/index.md).

## The six questions

| # | Question | What it shows | A weak answer |
|---|---|---|---|
| 1 | What did I build? | Scope and scale, in nouns and numbers | "A homelab" |
| 2 | Why did I build it? | That I chose this design instead of following a tutorial | "To learn networking" |
| 3 | What broke? | That I went past the happy path | "Nothing, it worked" |
| 4 | What hasn't broken? | The baseline I proved stable, which bounded the search | "Everything else was fine" |
| 5 | How did I find it? | The diagnostic method | "I searched the error" |
| 6 | How did I recover? | Ownership through to verification | "I rebuilt the VM" |

Question 5 is the one that cannot be copied from a build guide. Questions 1 and 2 can.

Three rules make the answers usable:

- **Name the ground truth I checked, not the conclusion I reached.** `sockstat -4 -p 67` showing dnsmasq owning the port beats "there was a conflict".
- **End question 5 at verification, not at the fix.** The fix is a claim. The lease landing in the log is proof.
- **Say what hasn't broken in the same breath as what has.** The parts I proved stable bounded the search, and later they are the only record of the lab's known-good state.

## The eight-field record

The six questions decide what to capture; these fields decide the order. The same structure every time.

| Field | What goes in it | Kea example |
|---|---|---|
| Symptom | What was observed, not my theory | No lease on any VLAN; clients fell back to link-local |
| When it started | A timestamp, or the change that preceded it | Right after the OPNsense reinstall |
| Who was affected | Count and scope, including who was not | All DHCP clients on four VLANs; statically addressed hosts unaffected |
| Cause | One sentence: mechanism, not blame | Legacy dnsmasq held port 67, so Kea could not bind it |
| How I found it | Logs and commands, verbatim | `configctl kea status` (misleading), `sockstat -4 -p 67` (decisive), `/var/log/kea/latest.log` |
| Recovery steps | The exact order, reproducible by someone else | Disable dnsmasq, confirm Unbound still serves DNS, restart both, re-check the socket |
| Verification | The observation that proved it, not the action I took | Full DISCOVER, OFFER, REQUEST, ACK in the Kea log; lease inside the pool; routed ping from two VLANs |
| Prevention | One action, one owner, one date | Add the socket check to the post-reinstall checklist; owner me; before the next rebuild |

Three constraints keep the record usable:

- **Blameless, even when I am the only suspect.** Write the cause as a mechanism ("the reinstall left both DHCP services enabled"), not as a confession.
- **One follow-up action with a named owner.** Two or more and none happen. The owner is me until the lab has other people in it; writing the name anyway is what makes the habit transfer.
- **Facts over guesses, marked as such.** A cause that merely fits the evidence is a hypothesis until a test rules out the alternatives. "Probable cause, not confirmed" is a stronger entry than false certainty.

The [incident report template](incident-report-template.md) has more room (timeline, impact, severity) and suits an alert. This record suits a fault I fixed myself.

## Copy-paste template

```markdown
# Write-up: <one line>

**Date:** <date>, written <date>
**Broke on purpose:** Y or N
**Long version:** <link to the debrief, if any>

## 1. What I built
## 2. Why I built it
## 3. What broke
## 4. What hasn't broken
## 5. How I found it
(a fenced block of the real commands and output, or "not saved")
## 6. How I recovered
(what proved it: the word "verified")

**Follow-up action.** <one action>. Owner: <name>. Due: <date>.
```

`docs/scripts/ci/writeup_check.py` checks every file in `docs/writeups/`: the six sections in order, a block of real output (or the words "not saved") in section 5, the word "verified" in section 6, exactly one follow-up with an owner and a date, and the "Broke on purpose" field. It runs in CI. It cannot tell whether the content is true or the cause is only a hypothesis; that part stays with me. It has 8 unit tests.

## Rules of the habit

- **Write within 24 hours.** The fix survives in memory; the wrong assumption I held for twenty minutes does not, and it is the most useful part of question 4.
- **Fifteen minutes, five paragraphs.** If it takes an hour I have drifted into writing documentation. Documentation is the long debrief.
- **Paste output verbatim.** Paraphrased output proves nothing. If I did not save the output, the write-up says so, and I save it next time.
- **One write-up per failure, not per lab.** A lab with three distinct breaks is three entries.
- **Write it even when nothing broke.** Question 3 then reads "nothing broke, and here is the check I ran to prove it".
- **"I never found the root cause" is a legitimate entry.** Say what I ruled out, what I would check next with more time, and what I set up to detect a recurrence.
- **Write it so someone else can follow it.** A colleague should be able to reproduce the recovery from the write-up alone. That is also the test of whether I understood the fix.

## Queue: lab nodes and the break worth capturing

Two nodes were already built and only need writing down; the rest need a break engineered first. For an engineered break the write-up says so (the debrief's "broke on purpose" field is Y), and I plant the fault, walk away, then come back and find it as if I had not planted it. Statuses below are what this repository says, not the status in the document I took the idea from.

| Lab node | Status | The break worth capturing |
|---|---|---|
| Kea DHCP and dnsmasq port conflict | Written ([write-up](../writeups/kea-silent-dhcp.md)) | Done |
| Time and a Floating block | Written ([write-up](../writeups/ntp-clock-skew.md)) | Done |
| OPNsense rebuild after a kernel panic | Built; no debrief yet | Getting back to a known-good configuration from nothing, and what I wish I had backed up |
| Client NO-CARRIER during VLAN testing | Built; [draft debrief](../debriefs/debrief-no-carrier-cable-fault.md) needs my notes | A layer-1 fault that looked like a configuration problem, and when to stop reading configs |
| AD DS: OUs, GPOs, delegation | Partly built | Mis-scope a security filter, then recover; restore a deleted OU from the AD Recycle Bin |
| Remote-access VPN | Built in part (WireGuard, NetBird, OpenVPN export) | A certificate or CA mismatch; a split-tunnel route that never gets pushed |
| Backup and restore (Proxmox Backup Server) | Planned | Destroy a VM on purpose, restore it, and time the restore |
| Monitoring and logging | Planned (collector being built) | Fill a disk and see whether the alert fired before I noticed |
| Azure and Entra hybrid | Planned | A sync conflict or a duplicate user principal name, and what the sync error actually said |

## Related

- Plans that produce evidence: [control evidence](../plans/control-evidence.md), [security drills](../plans/security-drills.md), [service management](../plans/service-management.md).
- Templates: [debrief](debrief-template.md), [incident report](incident-report-template.md), [evidence record](evidence-record-template.md).
