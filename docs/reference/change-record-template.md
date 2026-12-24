# Change record template

Fill this in before a change that could break something, and finish it afterwards. The snapshot name goes in the rollback line so I can undo the change quickly.

| Field | Entry |
|---|---|
| Date and change title | |
| What and why | |
| Type | Standard (routine, pre-approved) · Normal · Emergency |
| Risk | Low · Medium · High, and what could break |
| Test plan | How I will prove it worked, with the exact command or scan |
| Rollback | Snapshot name or config backup, and the steps to restore |
| Result | Worked · Partly · Rolled back, with evidence |
| Follow-up | As-built page updated? Debrief written? |

Example: *Add NTP pass rules.* Type: normal. Risk: low, a rule in the wrong place could open a path. Test: `w32tm /stripchart` from a host in the VLAN. Rollback: OPNsense config export. Result: filled in afterwards.
