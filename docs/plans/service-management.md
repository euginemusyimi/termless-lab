# Plan: running the lab like a service desk

ITIL describes common practices for running IT services. I use its vocabulary on my own lab work. The practices matter more to me than the exam, and I will decide about the exam after reading PeopleCert's current page: ITIL Version 5 was released in February 2026, and ITIL 4 Foundation stays recognised during the transition.

## How my lab maps to ITIL practices

| Practice | What it means | What I already have | To add |
|---|---|---|---|
| Incident management | Restore service quickly | [Debriefs](../debriefs/index.md): symptom, diagnosis, fix | A ticket for each new fault |
| Problem management | Find and remove the root cause | The root-cause section of each debrief; the [VLAN tag recurrence](../debriefs/debrief-vlan-tag-recurrence.md) was a problem, not one incident, because it came back three times | A known-error list |
| Change enablement | Make changes with controlled risk | Snapshot before each change; the as-built change log | The [change record](../reference/change-record-template.md) |
| Service request management | Handle routine requests | Onboarding and offboarding runbooks (planned) | Request tickets |
| Knowledge management | Keep what I learned usable | [Runbooks](../runbooks/gateway-unreachable.md) and the [concept map](../concept-map.md) | More runbooks |
| Configuration management | Know what exists | The hosts table in the [as-built record](../as-built.md) | NetBox for addresses and VLANs |
| Monitoring and event management | Detect problems early | None yet | Zabbix or LibreNMS |
| Service level management | Agree and measure targets | None | Timed restores as targets, for example "restore DC01 within a stated time" |
| Continual improvement | Keep improving | "What I would do differently" in each debrief | A list of improvements with owners (me) and dates |

I also use ITIL's guiding principles: start where I am, progress in small steps with feedback, and keep it simple and practical.

## Tooling

A free ticketing tool (GLPI, osTicket or Zammad) so every change and fault has a ticket. Status: 🔲 planned.

## Related

- Incidents from the drills are logged as tickets: [security drills](security-drills.md).
- Controls and their evidence records: [control evidence](control-evidence.md).
- Response-time metrics from incident records: [detection and analysis](detection-and-analysis.md#12-measuring-response).
- A fault I fixed myself is recorded as a six-question write-up with an eight-field record: [evidence write-up](../reference/evidence-writeup.md).
- Source of truth, lifecycle register, change window and on-call note: [network operations](network-operations.md).
- A change record and rollback for each architecture phase: [enterprise architecture plan](enterprise-architecture.md).
