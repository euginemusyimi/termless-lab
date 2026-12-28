#!/usr/bin/env python3
"""log_triage.py - first-pass triage of login logs.

Reads one or both of:
  --auth-log FILE   Linux sshd lines (syslog or ISO-8601 timestamps)
  --win-csv FILE    Windows Security events 4624/4625 exported to CSV with the
                    columns: time,event_id,user,ip,logon_type
                    (see docs/plans/platform-skills.md for the export command)

and reports, per source address:
  BRUTE-FORCE      many failures inside a short window
  SPRAY            one address failing against many different accounts
  FAIL-THEN-SUCCESS  failures followed by a success from the same address
  EXTERNAL-LOGIN   a successful login from an address outside the lab ranges

It is a triage helper, not a detector. A finding is a prompt to look at the
raw log, not a verdict. Standard library only. Exit code 1 if any HIGH finding.
"""
from __future__ import annotations

import argparse
import csv
import ipaddress
import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}

RE_SYSLOG = re.compile(r"^(?P<mon>[A-Z][a-z]{2})\s+(?P<day>\d{1,2})\s+(?P<time>\d{2}:\d{2}:\d{2})\s+\S+\s+sshd(?:\[\d+\])?:\s+(?P<msg>.*)$")
RE_ISO = re.compile(r"^(?P<ts>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?)\s+\S+\s+sshd(?:\[\d+\])?:\s+(?P<msg>.*)$")
RE_FAIL = re.compile(r"^Failed (?:password|publickey|keyboard-interactive/pam) for (?:invalid user )?(?P<user>\S+) from (?P<ip>[0-9a-fA-F:.]+) port \d+")
RE_OK = re.compile(r"^Accepted (?:password|publickey|keyboard-interactive/pam) for (?P<user>\S+) from (?P<ip>[0-9a-fA-F:.]+) port \d+")

# Addresses treated as "inside the lab". Python's is_private also covers the
# documentation ranges, which would hide test data, so list the ranges.
INTERNAL = [ipaddress.ip_network(n) for n in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8",
    "169.254.0.0/16", "::1/128", "fe80::/10", "fc00::/7")]

WIN_SUCCESS_TYPES = {"2", "3", "7", "10", "11"}


@dataclass(frozen=True)
class Event:
    when: datetime
    kind: str          # "fail" or "ok"
    user: str
    ip: str
    source: str        # "sshd" or "windows"


def is_internal(ip: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(addr in net for net in INTERNAL)


def parse_auth_log(lines, year: int):
    for line in lines:
        line = line.rstrip("\n")
        when = None
        m = RE_ISO.match(line)
        if m:
            ts = m.group("ts").replace("Z", "+00:00")
            try:
                when = datetime.fromisoformat(ts)
            except ValueError:
                continue
            msg = m.group("msg")
        else:
            m = RE_SYSLOG.match(line)
            if not m or m.group("mon") not in MONTHS:
                continue
            try:
                when = datetime.strptime(
                    f"{year} {MONTHS[m.group('mon')]} {m.group('day')} {m.group('time')}",
                    "%Y %m %d %H:%M:%S")
            except ValueError:
                continue
            msg = m.group("msg")
        if when.tzinfo is not None:
            when = when.astimezone(timezone.utc).replace(tzinfo=None)
        f = RE_FAIL.match(msg)
        if f:
            yield Event(when, "fail", f.group("user"), f.group("ip"), "sshd")
            continue
        o = RE_OK.match(msg)
        if o:
            yield Event(when, "ok", o.group("user"), o.group("ip"), "sshd")


def parse_win_csv(fh):
    reader = csv.DictReader(fh)
    need = {"time", "event_id", "user", "ip"}
    if not need.issubset({(c or "").strip().lower() for c in (reader.fieldnames or [])}):
        raise SystemExit("win-csv needs columns: time,event_id,user,ip[,logon_type]")
    for row in reader:
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        eid, ip = row["event_id"], row["ip"]
        if eid not in ("4624", "4625") or ip in ("", "-", "::1", "127.0.0.1"):
            continue
        if eid == "4624" and row.get("logon_type", "") not in WIN_SUCCESS_TYPES:
            continue
        try:
            when = datetime.fromisoformat(row["time"].replace("Z", "+00:00"))
        except ValueError:
            continue
        if when.tzinfo is not None:
            when = when.astimezone(timezone.utc).replace(tzinfo=None)
        yield Event(when, "fail" if eid == "4625" else "ok", row["user"], ip, "windows")


def burst(times, threshold: int, window: timedelta) -> bool:
    times = sorted(times)
    for i in range(len(times) - threshold + 1):
        if times[i + threshold - 1] - times[i] <= window:
            return True
    return False


def analyse(events, threshold=5, window_s=60, spray_users=5):
    window = timedelta(seconds=window_s)
    by_ip = defaultdict(list)
    for e in events:
        by_ip[e.ip].append(e)
    findings = []
    for ip, evs in sorted(by_ip.items()):
        fails = [e for e in evs if e.kind == "fail"]
        oks = [e for e in evs if e.kind == "ok"]
        users = sorted({e.user for e in fails})
        if fails and burst([e.when for e in fails], threshold, window):
            findings.append(dict(severity="high", rule="BRUTE-FORCE", ip=ip,
                                 detail=f"{len(fails)} failures, {threshold}+ within {window_s}s, users tried: {len(users)}"))
        if len(users) >= spray_users:
            findings.append(dict(severity="high", rule="SPRAY", ip=ip,
                                 detail=f"failed against {len(users)} different accounts: {', '.join(users[:8])}"))
        if len(fails) >= threshold and oks:
            first_fail = min(e.when for e in fails)
            later = [e for e in oks if e.when >= first_fail]
            if later:
                e = min(later, key=lambda x: x.when)
                findings.append(dict(severity="high", rule="FAIL-THEN-SUCCESS", ip=ip,
                                     detail=f"{len(fails)} failures then success as '{e.user}' at {e.when.isoformat()}"))
        ext_ok = [e for e in oks if not is_internal(ip)]
        if ext_ok:
            findings.append(dict(severity="medium", rule="EXTERNAL-LOGIN", ip=ip,
                                 detail=f"{len(ext_ok)} successful login(s) from outside lab ranges, accounts: {', '.join(sorted({e.user for e in ext_ok}))}"))
    order = {"high": 0, "medium": 1}
    findings.sort(key=lambda f: (order[f["severity"]], f["rule"], f["ip"]))
    summary = {
        "events": len(events),
        "failures": sum(1 for e in events if e.kind == "fail"),
        "successes": sum(1 for e in events if e.kind == "ok"),
        "top_failing_ips": sorted(
            ((ip, sum(1 for e in evs if e.kind == "fail")) for ip, evs in by_ip.items()),
            key=lambda t: (-t[1], t[0]))[:5],
    }
    return findings, summary


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Triage sshd / Windows login logs.")
    p.add_argument("--auth-log", help="Linux auth.log or journal export of sshd")
    p.add_argument("--win-csv", help="CSV of Windows 4624/4625 events")
    p.add_argument("--year", type=int, default=datetime.now().year,
                   help="year for syslog-style lines that carry none (default: this year)")
    p.add_argument("--threshold", type=int, default=5, help="failures that make a burst (default 5)")
    p.add_argument("--window", type=int, default=60, help="burst window in seconds (default 60)")
    p.add_argument("--spray-users", type=int, default=5, help="distinct accounts that make a spray (default 5)")
    p.add_argument("--format", choices=("text", "json"), default="text")
    a = p.parse_args(argv)
    if not (a.auth_log or a.win_csv):
        p.error("give --auth-log and/or --win-csv")
    events = []
    if a.auth_log:
        with open(a.auth_log, encoding="utf-8", errors="replace") as fh:
            events += list(parse_auth_log(fh, a.year))
    if a.win_csv:
        with open(a.win_csv, newline="", encoding="utf-8-sig") as fh:
            events += list(parse_win_csv(fh))
    findings, summary = analyse(events, a.threshold, a.window, a.spray_users)
    if a.format == "json":
        print(json.dumps({"summary": summary, "findings": findings}, indent=2))
    else:
        print(f"events {summary['events']}  failures {summary['failures']}  successes {summary['successes']}")
        for ip, n in summary["top_failing_ips"]:
            if n:
                print(f"  top failing source {ip}: {n}")
        if not findings:
            print("no findings")
        for f in findings:
            print(f"[{f['severity'].upper():6}] {f['rule']:<18} {f['ip']:<16} {f['detail']}")
    return 1 if any(f["severity"] == "high" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
