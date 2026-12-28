#!/usr/bin/env python3
"""incident_metrics.py - detection and response times from an incident log.

Input: a CSV with the columns
    id,severity,occurred,detected,contained,resolved
ISO 8601 times. `occurred` is when the problem really began (often only known after the
investigation) and may be blank. From these:
    time to detect  = detected  - occurred        (rows without `occurred` are left out)
    time to contain = contained - detected
    time to resolve = resolved  - detected
Mean and median are shown per severity. With only a handful of incidents these numbers
describe those incidents; they are not a trend. Missing or out-of-order times are listed,
not guessed. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys
from collections import defaultdict
from datetime import datetime, timezone


def t(s):
    s = (s or "").strip()
    if not s:
        return None
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d.astimezone(timezone.utc) if d.tzinfo else d.replace(tzinfo=timezone.utc)


def minutes(a, b):
    return None if a is None or b is None else (b - a).total_seconds() / 60


def analyse(rows):
    series = defaultdict(lambda: defaultdict(list))
    problems, no_occurred, open_items = [], 0, 0
    for r in rows:
        iid, sev = r.get("id", "?"), (r.get("severity") or "unrated").lower()
        try:
            occ, det, con, res = (t(r.get(k)) for k in ("occurred", "detected", "contained", "resolved"))
        except ValueError:
            problems.append(f"{iid}: a time could not be read")
            continue
        if occ is None:
            no_occurred += 1
        if res is None:
            open_items += 1
        for name, a, b in (("detect", occ, det), ("contain", det, con), ("resolve", det, res)):
            if a is None or b is None:
                if name != "detect" and a is None and b is not None:
                    problems.append(f"{iid}: has a {name} time but no detection time")
                continue
            m = minutes(a, b)
            if m < 0:
                problems.append(f"{iid}: time to {name} is negative; check the order of the times")
                continue
            series[sev][name].append(m)
            series["all"][name].append(m)
    if no_occurred:
        problems.append(f"{no_occurred} incident(s) have no 'occurred' time and are left out of time to detect")
    if open_items:
        problems.append(f"{open_items} incident(s) have no resolved time and are left out of time to resolve")
    return series, problems


def fmt(m):
    if m is None:
        return "-"
    return f"{m:.0f} min" if m < 120 else f"{m / 60:.1f} h" if m < 2880 else f"{m / 1440:.1f} d"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Detection and response metrics.")
    ap.add_argument("csv_file")
    a = ap.parse_args(argv)
    try:
        with open(a.csv_file, newline="", encoding="utf-8-sig") as fh:
            rows = [{(k or "").strip().lower(): v for k, v in r.items()} for r in csv.DictReader(fh)]
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    series, problems = analyse(rows)
    print(f"{len(rows)} incident(s)")
    print(f"{'severity':<10}{'metric':<9}{'n':>3}{'mean':>10}{'median':>10}")
    for sev in sorted(series, key=lambda s: (s == "all", s)):
        for name in ("detect", "contain", "resolve"):
            v = series[sev][name]
            if v:
                print(f"{sev:<10}{name:<9}{len(v):>3}{fmt(statistics.mean(v)):>10}{fmt(statistics.median(v)):>10}")
    for p in problems:
        print("note:", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
