#!/usr/bin/env python3
"""playbook_runner.py - a small, local, SOAR-style playbook runner (orchestration, automation, response).

    playbook_runner.py --alerts alerts.jsonl --playbook playbook.json --out DIR [--approve-block]

alerts.jsonl: one JSON object per line, for example the output of my own detection scripts
rewritten as JSON:  {"id":"A1","rule":"BRUTE-FORCE","severity":"high","src_ip":"203.0.113.9","user":"alice","host":"srv01"}

playbook.json:
  {"never_block": ["10.10.20.1", "10.10.20.10"],          addresses that must never be proposed or blocked
   "rules": [{"match": {"rule": "BRUTE-FORCE", "min_severity": "medium"},
              "actions": ["ticket", "block_ip", "propose_disable_user"]}]}

Actions:
  ticket                 write a Markdown incident stub (OUT/tickets/<id>.md)
  block_ip               add the source address to OUT/blocklist.txt, but ONLY with --approve-block;
                         otherwise it is listed as proposed. Internal (RFC 1918, loopback, link-local)
                         addresses and anything in never_block are always refused. The file is a plain
                         list I can review and then load into a firewall alias by hand.
  propose_disable_user   writes a recommendation only. This script never changes an account.
Every decision, including refusals, is appended to OUT/audit.jsonl. Nothing here talks to a
network, firewall or directory. A real SOAR tool differs in scale, integrations and approvals;
this exists to practise the logic: trigger, enrich, decide, act with a guard, record.
Exit code 0, or 2 on bad input. Standard library only.
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import sys
from datetime import datetime, timezone

SEV = {"low": 1, "medium": 2, "high": 3, "critical": 4}
ACTIONS = {"ticket", "block_ip", "propose_disable_user"}
SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


INTERNAL = [ipaddress.ip_network(n) for n in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8", "169.254.0.0/16", "100.64.0.0/10",
    "0.0.0.0/8", "224.0.0.0/4", "240.0.0.0/4", "::1/128", "fc00::/7", "fe80::/10", "ff00::/8", "::/128")]


def is_internal(ip: str) -> bool:
    """True for addresses I must never block. Python's is_private also covers the documentation
    ranges (192.0.2.0/24 and friends), which I want treated as ordinary external addresses in samples."""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return True   # unparseable: treat as not blockable
    return any(a in n for n in INTERNAL if n.version == a.version)


def matches(alert, m):
    if "rule" in m and alert.get("rule") != m["rule"]:
        return False
    if "min_severity" in m and SEV.get(str(alert.get("severity", "")).lower(), 0) < SEV[m["min_severity"]]:
        return False
    return True


def validate_playbook(pb):
    if not isinstance(pb, dict) or not isinstance(pb.get("rules"), list):
        raise ValueError("playbook needs a 'rules' list")
    for r in pb["rules"]:
        bad = set(r.get("actions", [])) - ACTIONS
        if bad:
            raise ValueError(f"unknown action(s): {', '.join(sorted(bad))}")
        ms = r.get("match", {}).get("min_severity")
        if ms and ms not in SEV:
            raise ValueError(f"unknown severity '{ms}'")
    for ip in pb.get("never_block", []):
        ipaddress.ip_address(ip)


def run(alerts, pb, out, approve_block=False, now=None):
    validate_playbook(pb)
    os.makedirs(os.path.join(out, "tickets"), exist_ok=True)
    never = set(pb.get("never_block", []))
    block_path = os.path.join(out, "blocklist.txt")
    blocked = set()
    if os.path.exists(block_path):
        with open(block_path, encoding="utf-8") as fh:
            blocked = {ln.strip() for ln in fh if ln.strip() and not ln.startswith("#")}
    audit, now = [], (now or datetime.now(timezone.utc)).isoformat()

    def log(alert, action, outcome, detail=""):
        audit.append(dict(time=now, alert=alert.get("id"), rule=alert.get("rule"), action=action, outcome=outcome, detail=detail))

    for al in alerts:
        aid = str(al.get("id", ""))
        if not SAFE_ID.match(aid):
            log(al, "-", "skipped", "alert id missing or not a safe file name")
            continue
        hit = [r for r in pb["rules"] if matches(al, r.get("match", {}))]
        if not hit:
            log(al, "-", "no-playbook")
            continue
        for r in hit:
            for act in r.get("actions", []):
                if act == "ticket":
                    p = os.path.join(out, "tickets", f"{aid}.md")
                    with open(p, "w", encoding="utf-8") as fh:
                        fh.write(f"# Incident {aid}: {al.get('rule')}\n\nSeverity: {al.get('severity')}\nHost: {al.get('host', '-')}\n"
                                 f"User: {al.get('user', '-')}\nSource: {al.get('src_ip', '-')}\nOpened by playbook: {now}\n\n"
                                 "## Analyst to fill in\n- Verdict:\n- Evidence:\n- Containment:\n- Follow-up:\n")
                    log(al, act, "written", p)
                elif act == "block_ip":
                    ip = str(al.get("src_ip", ""))
                    if not ip:
                        log(al, act, "refused", "no src_ip")
                    elif ip in never or is_internal(ip):
                        log(al, act, "refused", f"{ip} is internal or on the never-block list")
                    elif ip in blocked:
                        log(al, act, "already-listed", ip)
                    elif not approve_block:
                        log(al, act, "proposed", f"{ip} (run with --approve-block after review)")
                    else:
                        blocked.add(ip)
                        log(al, act, "added", ip)
                elif act == "propose_disable_user":
                    log(al, act, "proposed", f"review whether to disable '{al.get('user', '?')}' (not done by this script)")
    with open(block_path, "w", encoding="utf-8") as fh:
        fh.write("# reviewed blocklist, one address per line\n" + "".join(f"{i}\n" for i in sorted(blocked, key=ipaddress.ip_address)))
    with open(os.path.join(out, "audit.jsonl"), "a", encoding="utf-8") as fh:
        for e in audit:
            fh.write(json.dumps(e) + "\n")
    return audit


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Local SOAR-style playbook runner.")
    ap.add_argument("--alerts", required=True)
    ap.add_argument("--playbook", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--approve-block", action="store_true")
    a = ap.parse_args(argv)
    try:
        with open(a.alerts, encoding="utf-8") as fh:
            alerts = [json.loads(ln) for ln in fh if ln.strip()]
        with open(a.playbook, encoding="utf-8") as fh:
            pb = json.load(fh)
        audit = run(alerts, pb, a.out, a.approve_block)
    except (OSError, ValueError, TypeError, AttributeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for e in audit:
        print(f"{e['alert'] or '?':<8} {e['action']:<22} {e['outcome']:<14} {e['detail']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
