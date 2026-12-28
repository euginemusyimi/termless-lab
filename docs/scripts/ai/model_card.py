#!/usr/bin/env python3
"""Turn an agent record (JSON) into a model card + risk-assessment draft (Markdown). Standard library only.

Fails (exit 2) if a required field is missing, so an agent cannot ship without answering the basics.
It prints a SCREENING checklist, not a legal classification: whether a system is "high-risk" under the
EU AI Act depends on its use case (Annex III / Annex I) and needs a person who has read the Act.
Fields flagged for review: personal data used, decisions about people, no human review, external tools
with write access, no logging. The output is a draft for a human to read, correct and sign off.
"""
import json
import sys

REQUIRED = ["name", "owner", "purpose", "model", "data_sources", "tools", "human_review", "logging", "personal_data", "affects_people"]


def screen(rec):
    flags = []
    if rec.get("personal_data"):
        flags.append("uses personal data: privacy assessment and retention rule needed")
    if rec.get("affects_people"):
        flags.append("its output affects people: check the EU AI Act use-case lists with a person who has read them")
    if not rec.get("human_review"):
        flags.append("no human review step recorded")
    if not rec.get("logging"):
        flags.append("no logging recorded")
    for t in rec.get("tools", []):
        if t.get("access", "read") != "read":
            flags.append(f"tool '{t.get('name')}' has {t.get('access')} access: blast radius needs a written limit")
    return flags


def render(rec):
    missing = [k for k in REQUIRED if k not in rec or rec[k] in ("", None)]
    if missing:
        raise ValueError("missing fields: " + ", ".join(missing))
    flags = screen(rec)
    tools = "\n".join(f"- `{t['name']}`: {t.get('access', 'read')}" for t in rec["tools"]) or "- none"
    src = "\n".join(f"- {s}" for s in rec["data_sources"]) or "- none"
    fl = "\n".join(f"- [ ] {f}" for f in flags) or "- none raised by this screen"
    return f"""# Model card (draft): {rec['name']}

**Owner:** {rec['owner']}  
**Purpose:** {rec['purpose']}  
**Model:** {rec['model']}  
**Status:** DRAFT. Not reviewed by a person yet.

## Data sources
{src}

## Tools and access
{tools}

## Controls recorded
- Human review: {'yes' if rec['human_review'] else 'NO'}
- Logging: {'yes' if rec['logging'] else 'NO'}
- Personal data: {'yes' if rec['personal_data'] else 'no'}
- Affects decisions about people: {'yes' if rec['affects_people'] else 'no'}

## Risk screen (checklist, not a legal classification)
{fl}

## Known limits
{rec.get('known_limits', 'Not filled in. Add measured failure rates from the fuzz gate and the write-ups.')}
"""


if __name__ == "__main__":
    try:
        print(render(json.load(open(sys.argv[1]))))
    except (ValueError, OSError) as e:
        print("error:", e)
        sys.exit(2)
