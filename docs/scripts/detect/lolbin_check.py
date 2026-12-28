#!/usr/bin/env python3
"""lolbin_check.py - flag "living off the land" use of built-in Windows tools.

Input: a CSV of process-creation events with the columns
    time,host,user,parent_image,image,command_line
(Sysmon event ID 1, or Security event 4688 when command-line auditing is on; the
plan page has a PowerShell export). Each row is checked against a short list of
patterns that are common in real intrusions. A match shows the tool was used in a
suspicious way, not that an attack happened: admins use some of these on purpose.
MITRE ATT&CK technique ids are given as a starting point; confirm them on attack.mitre.org.
Exit code 1 if any HIGH finding. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import ntpath
import re
import sys

USER_WRITABLE = r"(?i)(\\users\\[^\\]+\\(appdata|downloads|desktop)|\\temp\\|\\programdata\\|\\users\\public\\)"
OFFICE = {"winword.exe", "excel.exe", "powerpnt.exe", "outlook.exe", "onenote.exe", "msaccess.exe"}
SPAWN = {"cmd.exe", "powershell.exe", "pwsh.exe", "wscript.exe", "cscript.exe", "mshta.exe", "rundll32.exe", "regsvr32.exe"}

# (rule id, severity, tool, regex on the command line or None, ATT&CK, what it suggests)
RULES = [
    ("CERTUTIL-DOWNLOAD", "high", "certutil.exe", r"(?i)-urlcache|-verifyctl.*http|-ping.*http", "T1105", "certutil used to download a file"),
    ("CERTUTIL-DECODE", "medium", "certutil.exe", r"(?i)\s-(decode|encode)(hex)?\b", "T1140", "certutil used to decode or encode a file"),
    ("BITSADMIN-TRANSFER", "high", "bitsadmin.exe", r"(?i)/transfer|/addfile|/create.*/addfile", "T1197", "BITS job used to move a file"),
    ("MSHTA-REMOTE", "high", "mshta.exe", r"(?i)https?://|vbscript:|javascript:", "T1218.005", "mshta running remote or inline script"),
    ("RUNDLL32-SCRIPT", "high", "rundll32.exe", r"(?i)javascript:|mshtml.*RunHTMLApplication", "T1218.011", "rundll32 running script"),
    ("RUNDLL32-MINIDUMP", "high", "rundll32.exe", r"(?i)comsvcs(\.dll)?.*(MiniDump|#24)", "T1003.001", "memory dump through comsvcs.dll (credential theft)"),
    ("REGSVR32-REMOTE", "high", "regsvr32.exe", r"(?i)/i:https?://|scrobj\.dll", "T1218.010", "regsvr32 loading a remote or scriptlet payload"),
    ("MSIEXEC-REMOTE", "medium", "msiexec.exe", r"(?i)https?://", "T1218.007", "msiexec installing from a URL"),
    ("INSTALLUTIL-TEMP", "medium", "installutil.exe", USER_WRITABLE, "T1218.004", "installutil running from a user-writable folder"),
    ("WMIC-REMOTE-EXEC", "medium", "wmic.exe", r"(?i)process\s+call\s+create|/node:", "T1047", "WMI process creation or remote node"),
    ("SHADOW-DELETE", "high", "vssadmin.exe", r"(?i)delete\s+shadows", "T1490", "volume shadow copies deleted (ransomware pattern)"),
    ("BCDEDIT-RECOVERY", "high", "bcdedit.exe", r"(?i)recoveryenabled\s+no|bootstatuspolicy\s+ignoreallfailures", "T1490", "recovery options disabled"),
]
PS_NAMES = {"powershell.exe", "pwsh.exe"}
RE_ENC = re.compile(r"(?i)(?:^|\s)-e(?:nc(?:odedcommand)?)?\s+([A-Za-z0-9+/=]{20,})")
RE_PS_BAD = re.compile(r"(?i)downloadstring|downloadfile|net\.webclient|invoke-webrequest|iwr\s|invoke-expression|\biex\b|-w(?:indowstyle)?\s+hidden|-nop\b.*-ep\s+bypass|frombase64string")


def basename(p: str) -> str:
    return ntpath.basename((p or "").strip().strip('"')).lower()


def check_row(row: dict):
    img, parent, cmd = basename(row.get("image")), basename(row.get("parent_image")), row.get("command_line") or ""
    out = []
    for rid, sev, tool, rx, tech, why in RULES:
        if img == tool and re.search(rx, cmd):
            out.append((rid, sev, tech, why))
    if img in PS_NAMES:
        if RE_ENC.search(cmd):
            out.append(("POWERSHELL-ENCODED", "high", "T1059.001", "encoded PowerShell command (decode it: ioc_tool.py decode-ps)"))
        elif RE_PS_BAD.search(cmd):
            out.append(("POWERSHELL-SUSPECT-ARGS", "medium", "T1059.001", "PowerShell downloading, hiding or bypassing policy"))
    if parent in OFFICE and img in SPAWN:
        out.append(("OFFICE-SPAWNS-SHELL", "high", "T1204.002", f"{parent} started {img}"))
    return out


def run(rows):
    findings = []
    for n, row in enumerate(rows, 1):
        for rid, sev, tech, why in check_row(row):
            findings.append(dict(row=n, severity=sev, rule=rid, attack=tech, host=row.get("host", ""),
                                 user=row.get("user", ""), time=row.get("time", ""), why=why,
                                 command=(row.get("command_line") or "")[:140]))
    order = {"high": 0, "medium": 1}
    findings.sort(key=lambda f: (order[f["severity"]], f["row"]))
    return findings


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Flag living-off-the-land process starts.")
    ap.add_argument("csv_file")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    a = ap.parse_args(argv)
    try:
        with open(a.csv_file, newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if rows and "image" not in {k.strip().lower() for k in rows[0]}:
        print("error: CSV needs the columns time,host,user,parent_image,image,command_line", file=sys.stderr)
        return 2
    rows = [{(k or "").strip().lower(): v for k, v in r.items()} for r in rows]
    findings = run(rows)
    if a.format == "json":
        print(json.dumps(findings, indent=2))
    else:
        print(f"{len(rows)} process events checked")
        for f in findings:
            print(f"[{f['severity'].upper():6}] {f['rule']:<24} {f['attack']:<10} {f['host']}/{f['user']} row {f['row']}: {f['why']}\n         {f['command']}")
        if not findings:
            print("no findings")
    return 1 if any(f["severity"] == "high" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
