#!/usr/bin/env python3
"""Summarise an exported device list from Intune (or any CSV with similar columns). Standard library only.

Flags per device:
  NONCOMPLIANT  compliance column is not "compliant"
  STALE         last check-in older than --stale-days (default 14, my own working value)
  UNENCRYPTED   encryption column says no/false/not encrypted
  OLD_OS        OS build below --min-build (optional; compares the third number of "10.0.26100.1")
  NO_OWNER      primary user empty
Column names differ between export types and portal versions, so they are a mapping you can change with
--col name=Header. I have NOT checked the real export's headers; the defaults match my sample file only.
Exit codes: 0 no flags, 2 flags found, 1 bad file or missing column.
"""
import argparse
import csv
import sys
from datetime import date, datetime

DEFAULT_COLS = {"name": "DeviceName", "compliance": "ComplianceState", "checkin": "LastCheckIn",
                "os": "OSVersion", "encrypted": "IsEncrypted", "user": "PrimaryUser"}


def parse_day(s):
    return datetime.fromisoformat(s.strip().replace("Z", "+00:00")).date()


def build_of(v):
    try:
        return int(v.split(".")[2])
    except (IndexError, ValueError):
        return None


def analyse(rows, today, stale_days=14, min_build=None, cols=None):
    c = dict(DEFAULT_COLS, **(cols or {}))
    out = []
    for r in rows:
        flags = []
        if r[c["compliance"]].strip().lower() != "compliant":
            flags.append("NONCOMPLIANT")
        try:
            if (today - parse_day(r[c["checkin"]])).days > stale_days:
                flags.append("STALE")
        except ValueError:
            flags.append("STALE")           # unreadable date is treated as stale, not hidden
        if r[c["encrypted"]].strip().lower() in ("no", "false", "0", "not encrypted", ""):
            flags.append("UNENCRYPTED")
        if min_build is not None:
            b = build_of(r[c["os"]])
            if b is None or b < min_build:
                flags.append("OLD_OS")
        if not r[c["user"]].strip():
            flags.append("NO_OWNER")
        out.append((r[c["name"]], flags))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--today", default=None, help="YYYY-MM-DD (default: today)")
    ap.add_argument("--stale-days", type=int, default=14)
    ap.add_argument("--min-build", type=int, default=None)
    ap.add_argument("--col", action="append", default=[], help="key=Header, e.g. compliance=Compliance")
    a = ap.parse_args(argv)
    try:
        cols = dict(x.split("=", 1) for x in a.col)
        with open(a.csv, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        today = date.fromisoformat(a.today) if a.today else date.today()
        res = analyse(rows, today, a.stale_days, a.min_build, cols)
    except (OSError, KeyError, ValueError) as e:
        print("bad input:", e)
        return 1
    flagged = [(n, f) for n, f in res if f]
    print(f"{len(res)} devices, {len(flagged)} flagged")
    for n, f in flagged:
        print(f"  {n}: {', '.join(f)}")
    return 2 if flagged else 0


if __name__ == "__main__":
    sys.exit(main())
