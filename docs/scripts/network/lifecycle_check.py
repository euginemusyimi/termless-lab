#!/usr/bin/env python3
"""Lifecycle register check: what is out of support, out of sale, or about to be.

Input: a CSV with columns
    item,kind,end_of_sale,end_of_support,notes
Dates are YYYY-MM-DD or blank. `kind` is free text (hardware, software, licence).

Findings, worst first:
  EXPIRED   end_of_support is in the past
  SOON      end_of_support is within --within days (default 180)
  NOSALE    end_of_sale is in the past but support continues
  UNKNOWN   no end_of_support date recorded
  OK        none of the above

The dates are whatever I enter; this tool does not know vendor dates. Check each
one against the vendor's own notice and write the notice's name in `notes`.

Usage: lifecycle_check.py register.csv [--within 180] [--today YYYY-MM-DD]
Exit code 0 if nothing is EXPIRED or SOON, 2 otherwise, 1 on a bad file.
"""
import argparse
import csv
import sys
from datetime import date, timedelta

ORDER = {"EXPIRED": 0, "SOON": 1, "NOSALE": 2, "UNKNOWN": 3, "OK": 4}


def parse(s):
    s = (s or "").strip()
    return date.fromisoformat(s) if s else None


def classify(row, today, within):
    eos, eosup = parse(row["end_of_sale"]), parse(row["end_of_support"])
    if eosup is None:
        return "UNKNOWN", "no end-of-support date recorded"
    if eosup < today:
        return "EXPIRED", f"support ended {eosup} ({(today - eosup).days} days ago)"
    if eosup <= today + timedelta(days=within):
        return "SOON", f"support ends {eosup} (in {(eosup - today).days} days)"
    if eos is not None and eos < today:
        return "NOSALE", f"no longer sold since {eos}; support to {eosup}"
    return "OK", f"support to {eosup}"


def run(path, today, within):
    with open(path, newline="", encoding="utf-8") as fh:
        rd = csv.DictReader(fh)
        need = {"item", "kind", "end_of_sale", "end_of_support", "notes"}
        if not rd.fieldnames or not need <= set(rd.fieldnames):
            raise ValueError("missing columns: " + ", ".join(sorted(need - set(rd.fieldnames or []))))
        out = []
        for n, r in enumerate(rd, start=2):
            try:
                status, why = classify(r, today, within)
            except ValueError:
                raise ValueError(f"line {n}: dates must be YYYY-MM-DD or blank")
            out.append((status, r["item"], r["kind"], why, r["notes"]))
    return sorted(out, key=lambda x: (ORDER[x[0]], x[1]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("csv")
    ap.add_argument("--within", type=int, default=180)
    ap.add_argument("--today", default=None)
    a = ap.parse_args(argv)
    try:
        today = date.fromisoformat(a.today) if a.today else date.today()
        res = run(a.csv, today, a.within)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for status, item, kind, why, notes in res:
        print(f"{status:8} {item} [{kind}]: {why}" + (f" -- {notes}" if notes else ""))
    return 2 if any(s in ("EXPIRED", "SOON") for s, *_ in res) else 0


if __name__ == "__main__":
    sys.exit(main())
