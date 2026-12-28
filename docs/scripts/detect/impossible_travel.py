#!/usr/bin/env python3
"""impossible_travel.py - flag sign-ins that imply faster-than-possible travel.

Input: a CSV of SUCCESSFUL sign-ins with the columns
    time,user,ip,location[,lat,lon]
`time` is ISO 8601. `lat` and `lon` are optional: when absent, `location` is looked up
(case-insensitive, "City" or "City, Country") in a small built-in table of large cities,
or in a CSV given with --gazetteer (name,lat,lon). Rows whose location cannot be placed
are counted and skipped, never guessed.

For each user, consecutive sign-ins are compared. A finding needs both a distance of at
least --min-km and an implied speed above --max-kmh (default 800, about airliner speed;
one vendor rule uses the same figure). VPNs, proxies, mobile carriers and wrong IP
geolocation cause false positives, so a finding is a lead for the account owner to
confirm. Entra ID Protection has its own impossible-travel detection that needs Entra ID
P2; this is the do-it-yourself version for exported logs. Exit code 1 if any finding.
Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone

CITIES = {
    "toronto": (43.65, -79.38), "vancouver": (49.28, -123.12), "new york": (40.71, -74.01),
    "los angeles": (34.05, -118.24), "chicago": (41.88, -87.63), "mexico city": (19.43, -99.13),
    "sao paulo": (-23.55, -46.63), "london": (51.51, -0.13), "paris": (48.86, 2.35),
    "berlin": (52.52, 13.40), "frankfurt": (50.11, 8.68), "amsterdam": (52.37, 4.90),
    "madrid": (40.42, -3.70), "istanbul": (41.01, 28.98), "moscow": (55.76, 37.62),
    "cairo": (30.04, 31.24), "lagos": (6.52, 3.38), "nairobi": (-1.29, 36.82),
    "johannesburg": (-26.20, 28.05), "dubai": (25.20, 55.27), "mumbai": (19.08, 72.88),
    "singapore": (1.35, 103.82), "hong kong": (22.32, 114.17), "beijing": (39.90, 116.41),
    "seoul": (37.57, 126.98), "tokyo": (35.68, 139.69), "sydney": (-33.87, 151.21),
}


def haversine_km(a, b) -> float:
    (la1, lo1), (la2, lo2) = a, b
    p1, p2 = math.radians(la1), math.radians(la2)
    dphi, dl = p2 - p1, math.radians(lo2 - lo1)
    h = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


def place(row, gaz):
    try:
        if row.get("lat") not in (None, "") and row.get("lon") not in (None, ""):
            return float(row["lat"]), float(row["lon"])
    except ValueError:
        return None
    loc = (row.get("location") or "").strip().lower()
    for key in (loc, loc.split(",")[0].strip()):
        if key in gaz:
            return gaz[key]
    return None


def parse_time(s: str):
    t = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
    return t.astimezone(timezone.utc) if t.tzinfo else t.replace(tzinfo=timezone.utc)


def analyse(rows, gaz=None, min_km=100.0, max_kmh=800.0):
    gaz = {**CITIES, **(gaz or {})}
    by_user, skipped = defaultdict(list), 0
    for r in rows:
        try:
            t = parse_time(r["time"])
        except (KeyError, ValueError):
            skipped += 1
            continue
        pos = place(r, gaz)
        if pos is None or not r.get("user"):
            skipped += 1
            continue
        by_user[r["user"].strip().lower()].append((t, pos, r.get("ip", ""), (r.get("location") or "").strip()))
    findings = []
    for user, evs in sorted(by_user.items()):
        evs.sort(key=lambda e: e[0])
        for (t1, p1, ip1, l1), (t2, p2, ip2, l2) in zip(evs, evs[1:]):
            km = haversine_km(p1, p2)
            hours = (t2 - t1).total_seconds() / 3600
            if km < min_km:
                continue
            speed = math.inf if hours <= 0 else km / hours
            if speed > max_kmh:
                findings.append(dict(user=user, from_location=l1, to_location=l2, from_ip=ip1, to_ip=ip2,
                                     km=round(km), minutes=round(hours * 60, 1),
                                     kmh=None if math.isinf(speed) else round(speed),
                                     first=t1.isoformat(), second=t2.isoformat()))
    return findings, skipped


def load_gazetteer(path):
    gaz = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            gaz[r["name"].strip().lower()] = (float(r["lat"]), float(r["lon"]))
    return gaz


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Flag impossible-travel sign-ins.")
    ap.add_argument("csv_file")
    ap.add_argument("--gazetteer", help="CSV name,lat,lon to add places")
    ap.add_argument("--min-km", type=float, default=100.0)
    ap.add_argument("--max-kmh", type=float, default=800.0)
    ap.add_argument("--format", choices=("text", "json"), default="text")
    a = ap.parse_args(argv)
    try:
        with open(a.csv_file, newline="", encoding="utf-8-sig") as fh:
            rows = [{(k or "").strip().lower(): v for k, v in r.items()} for r in csv.DictReader(fh)]
        gaz = load_gazetteer(a.gazetteer) if a.gazetteer else None
    except (OSError, KeyError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    findings, skipped = analyse(rows, gaz, a.min_km, a.max_kmh)
    if a.format == "json":
        print(json.dumps(dict(skipped=skipped, findings=findings), indent=2))
    else:
        print(f"{len(rows)} sign-ins read, {skipped} skipped (no usable time, user or place)")
        for f in findings:
            sp = "instant" if f["kmh"] is None else f"{f['kmh']} km/h"
            print(f"IMPOSSIBLE-TRAVEL {f['user']}: {f['from_location']} ({f['from_ip']}) -> {f['to_location']} ({f['to_ip']}), "
                  f"{f['km']} km in {f['minutes']} min = {sp}")
        if not findings:
            print("no findings")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
