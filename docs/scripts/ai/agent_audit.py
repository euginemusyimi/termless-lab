#!/usr/bin/env python3
"""Flag odd agent behaviour from a tool-call log, and revoke. Standard library only.

Input: JSONL, one call per line: {"ts": 123, "agent": "support-1", "tool": "tickets.read", "resource": "tickets"}
Policy: a JSON map  agent -> {"resources": [allowed resource names], "max_per_minute": N}.
Findings per call:
  OUT_OF_SCOPE  the agent touched a resource not in its policy (e.g. a support agent reading payroll)
  RATE          more than max_per_minute calls inside any 60-second window
  UNKNOWN_AGENT the agent has no policy
Revocation here is a callback you pass in (for the lab: add the agent's token id to a revoked set
in token_broker.py). Nothing in this file touches a network. Thresholds are my own working values.
"""
import json
import sys
from collections import defaultdict, deque


def analyse(events, policy, revoke=None):
    findings, recent, revoked = [], defaultdict(deque), set()
    for e in sorted(events, key=lambda x: x["ts"]):
        a = e["agent"]
        if a in revoked:
            findings.append((e["ts"], a, "AFTER_REVOKE", e["resource"]))
            continue
        pol = policy.get(a)
        hit = None
        if pol is None:
            hit = "UNKNOWN_AGENT"
        elif e["resource"] not in pol["resources"]:
            hit = "OUT_OF_SCOPE"
        else:
            q = recent[a]
            q.append(e["ts"])
            while q and e["ts"] - q[0] >= 60:
                q.popleft()
            if len(q) > pol["max_per_minute"]:
                hit = "RATE"
        if hit:
            findings.append((e["ts"], a, hit, e["resource"]))
            revoked.add(a)
            if revoke:
                revoke(a)
    return findings


if __name__ == "__main__":
    # Usage: agent_audit.py policy.json calls.jsonl
    pol = json.load(open(sys.argv[1]))
    ev = [json.loads(x) for x in open(sys.argv[2]) if x.strip()]
    f = analyse(ev, pol)
    for row in f:
        print(*row)
    sys.exit(2 if f else 0)
