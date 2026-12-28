#!/usr/bin/env python3
"""Access review helper: reconcile HR status, directory accounts and role rules.

Inputs (CSV, header row required):
  --hr        hr.csv        username,department,status            status: active | terminated | leave
  --accounts  accounts.csv  username,enabled,last_logon,groups     enabled: true|false ; last_logon: YYYY-MM-DD or empty ; groups: names joined with |
  --roles     roles.csv     department,allowed_groups             allowed_groups: names joined with |
Optional:
  --privileged "Domain Admins|Enterprise Admins|Administrators"   groups that always get a manual review line
  --stale-days 90   --as-of YYYY-MM-DD   --format text|csv

Findings:
  LEAVER-ENABLED   HR says terminated, account still enabled                        (high)
  LEAVER-GROUPS    terminated, disabled, but still a member of groups               (medium)
  ORPHAN           account has no HR record                                         (high)
  EXCESS-ACCESS    member of a group not allowed for the department (mover check)   (medium)
  STALE            enabled, no logon for N days (or never)                          (low)
  PRIVILEGED       member of a privileged group: needs a named owner to re-approve  (review)
  NO-ACCOUNT       active HR record with no account (joiner not provisioned)        (info)
This reads exports only. It never changes anything. Use fictional or redacted data when sharing.
"""
import argparse
import csv
import sys
from datetime import date, datetime

SEVERITY = {"LEAVER-ENABLED": "high", "ORPHAN": "high", "LEAVER-GROUPS": "medium",
            "EXCESS-ACCESS": "medium", "STALE": "low", "PRIVILEGED": "review", "NO-ACCOUNT": "info"}


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return [{k.strip().lower(): (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]


def split(s):
    return {x.strip() for x in s.split("|") if x.strip()}


def review(hr, accounts, roles, privileged=(), stale_days=90, as_of=None):
    as_of = as_of or date.today()
    hr_by = {r["username"].lower(): r for r in hr}
    allowed = {r["department"].lower(): split(r["allowed_groups"]) for r in roles}
    findings = []

    def add(kind, user, detail):
        findings.append({"finding": kind, "severity": SEVERITY[kind], "username": user, "detail": detail})

    acct_names = set()
    for a in accounts:
        user = a["username"].lower()
        acct_names.add(user)
        enabled = a.get("enabled", "").lower() == "true"
        groups = split(a.get("groups", ""))
        h = hr_by.get(user)
        if h is None:
            add("ORPHAN", user, "no HR record" + (" (account enabled)" if enabled else ""))
        else:
            status = h.get("status", "").lower()
            if status == "terminated":
                if enabled:
                    add("LEAVER-ENABLED", user, "terminated in HR but account is enabled")
                if groups:
                    add("LEAVER-GROUPS", user, "terminated; still in: " + ", ".join(sorted(groups)))
            else:
                dept = h.get("department", "").lower()
                if dept in allowed:
                    extra = groups - allowed[dept] - set(privileged)
                    if extra:
                        add("EXCESS-ACCESS", user, "not allowed for %s: %s" % (h["department"], ", ".join(sorted(extra))))
                else:
                    add("EXCESS-ACCESS", user, "department '%s' has no role rule; groups unreviewable" % h.get("department", ""))
        if enabled:
            ll = a.get("last_logon", "")
            try:
                age = (as_of - datetime.strptime(ll, "%Y-%m-%d").date()).days if ll else None
            except ValueError:
                age = None
            if age is None:
                add("STALE", user, "enabled, no valid last logon date")
            elif age > stale_days:
                add("STALE", user, "enabled, last logon %d days ago" % age)
        for g in sorted(groups & set(privileged)):
            add("PRIVILEGED", user, "member of " + g)

    for user, h in hr_by.items():
        if h.get("status", "").lower() == "active" and user not in acct_names:
            add("NO-ACCOUNT", user, "active in HR, no account found")

    order = {"high": 0, "medium": 1, "low": 2, "review": 3, "info": 4}
    findings.sort(key=lambda f: (order[f["severity"]], f["username"], f["finding"]))
    return findings


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--hr", required=True)
    p.add_argument("--accounts", required=True)
    p.add_argument("--roles", required=True)
    p.add_argument("--privileged", default="")
    p.add_argument("--stale-days", type=int, default=90)
    p.add_argument("--as-of", default="")
    p.add_argument("--format", choices=["text", "csv"], default="text")
    a = p.parse_args(argv)
    as_of = datetime.strptime(a.as_of, "%Y-%m-%d").date() if a.as_of else date.today()
    fs = review(read_csv(a.hr), read_csv(a.accounts), read_csv(a.roles), split(a.privileged), a.stale_days, as_of)
    if a.format == "csv":
        w = csv.DictWriter(sys.stdout, fieldnames=["finding", "severity", "username", "detail"])
        w.writeheader()
        w.writerows(fs)
    else:
        for f in fs:
            print("%-7s %-15s %-14s %s" % (f["severity"].upper(), f["finding"], f["username"], f["detail"]))
        print("\n%d findings (%d high)" % (len(fs), sum(1 for f in fs if f["severity"] == "high")))
    return 1 if any(f["severity"] == "high" for f in fs) else 0


if __name__ == "__main__":
    sys.exit(main())
