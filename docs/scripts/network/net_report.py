#!/usr/bin/env python3
"""Capacity, performance and availability report from interface samples.

Input: a CSV of polled samples, one row per interface per poll:
    timestamp,device,interface,in_bps,out_bps,link_bps,up
`up` is 1 or 0. Timestamps are only used for the report period.

For each interface the report gives the average and 95th-percentile
utilisation (the busier direction), the peak, and availability (share of
polls with up = 1). Thresholds are my own working values, not a standard,
and can be changed with --warn-util and --target-avail.

95th percentile uses nearest-rank: sort the samples, take the value at
position ceil(0.95 * n).

Usage: net_report.py samples.csv [--warn-util 70] [--target-avail 99.5]
Exit code 0 if nothing is flagged, 2 if any interface is flagged, 1 on a bad file.
Tested only on made-up data; not yet run against real polling data.
"""
import argparse
import csv
import math
import sys
from collections import defaultdict


def p95(values):
    s = sorted(values)
    return s[max(0, math.ceil(0.95 * len(s)) - 1)]


def load(path):
    rows, bad = [], 0
    with open(path, newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        need = {"timestamp", "device", "interface", "in_bps", "out_bps", "link_bps", "up"}
        if not rd.fieldnames or not need <= set(rd.fieldnames):
            raise ValueError("missing columns: " + ", ".join(sorted(need - set(rd.fieldnames or []))))
        for r in rd:
            try:
                link = float(r["link_bps"])
                if link <= 0:
                    raise ValueError
                up = int(r["up"])
                if up not in (0, 1):
                    raise ValueError
                rows.append({"ts": r["timestamp"], "key": (r["device"], r["interface"]),
                             "util": max(float(r["in_bps"]), float(r["out_bps"])) / link * 100.0,
                             "up": up})
            except (ValueError, TypeError):
                bad += 1
    return rows, bad


def summarise(rows, warn_util, target_avail):
    by = defaultdict(list)
    for r in rows:
        by[r["key"]].append(r)
    out = []
    for key in sorted(by):
        rs = by[key]
        utils = [r["util"] for r in rs if r["up"]]
        avail = 100.0 * sum(r["up"] for r in rs) / len(rs)
        item = {"device": key[0], "interface": key[1], "polls": len(rs),
                "avg": sum(utils) / len(utils) if utils else 0.0,
                "p95": p95(utils) if utils else 0.0,
                "peak": max(utils) if utils else 0.0, "avail": avail, "flags": []}
        if item["p95"] >= warn_util:
            item["flags"].append(f"p95 utilisation {item['p95']:.1f}% >= {warn_util:g}%")
        if avail < target_avail:
            item["flags"].append(f"availability {avail:.2f}% < {target_avail:g}%")
        out.append(item)
    return out


def render(items, rows, bad, warn_util, target_avail):
    ts = sorted(r["ts"] for r in rows)
    lines = ["# Network report", "",
             f"Period: {ts[0]} to {ts[-1]} ({len(rows)} samples, {bad} unusable rows skipped).",
             f"Flags: p95 utilisation at or above {warn_util:g}%, availability below {target_avail:g}%.", "",
             "| Device | Interface | Avg % | p95 % | Peak % | Availability % | Flags |",
             "|---|---|---|---|---|---|---|"]
    for i in items:
        lines.append(f"| {i['device']} | {i['interface']} | {i['avg']:.1f} | {i['p95']:.1f} | "
                     f"{i['peak']:.1f} | {i['avail']:.2f} | {'; '.join(i['flags']) or '-'} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("csv")
    ap.add_argument("--warn-util", type=float, default=70.0)
    ap.add_argument("--target-avail", type=float, default=99.5)
    a = ap.parse_args(argv)
    try:
        rows, bad = load(a.csv)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if not rows:
        print("error: no usable rows", file=sys.stderr)
        return 1
    items = summarise(rows, a.warn_util, a.target_avail)
    sys.stdout.write(render(items, rows, bad, a.warn_util, a.target_avail))
    return 2 if any(i["flags"] for i in items) else 0


if __name__ == "__main__":
    sys.exit(main())
