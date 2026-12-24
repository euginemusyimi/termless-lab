# Evidence record template

A control is only worth stating if I can show it works. For each control I keep one short record. The test is that someone who was not there could read it, and find the same thing I did.

| Field | What goes in it |
|---|---|
| Control | One sentence: what must be true (for example "leavers lose access within one working day"). |
| Scope | Which systems, accounts or data it covers, and what it does not cover. |
| Owner | Me, and the date I last checked. |
| How it works | The mechanism: the setting, rule, script or schedule that does it. |
| Test | What I did to prove it, step by step, so it can be repeated. |
| Evidence | The output, with a date and source: command output, log lines, screenshot, report. Redacted before publishing. |
| Result | Pass, fail or partly, and what I could not confirm. |
| Exceptions | Anything that deliberately does not follow the control, and why. |
| Next review | A date, and what triggers an earlier one. |

Rules I follow:

- Evidence is dated and comes from the system, not from my memory.
- A setting being on is not evidence that it works. I trigger it and show it firing.
- A failed test is recorded as a failure, with the fix and a re-test.
- Evidence that contains secrets, tenant IDs, public IPs or personal data is redacted before it is shared.

For a failure rather than a control, use the [six-question write-up](evidence-writeup.md); the same rules about verbatim output and dated evidence apply.
