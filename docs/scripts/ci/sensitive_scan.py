#!/usr/bin/env python3
"""sensitive_scan.py - pre-publish check for the Termless Lab repo.

Looks for things that must not be published:
  HIGH    files that should never be committed (.ovpn, config.xml, keys, state files, .env)
  HIGH    private-key blocks and well-known token shapes
  MEDIUM  public IPv4 addresses, e-mail addresses, MAC addresses
  MEDIUM  career-framing words (this repo is a lab record, not a pitch)

Put `scan:ignore` on a line to skip it (used where a page must *name* a pattern).
Standard library only. Exit code 1 if anything is found at or above --fail-on.
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import sys

SKIP_DIRS = {".git", "site", "node_modules", "__pycache__", ".venv"}
TEXT_EXT = {".md", ".yml", ".yaml", ".py", ".sh", ".ps1", ".bicep", ".kql", ".json", ".csv",
            ".txt", ".cfg", ".conf", ".toml", ".html", ".css", ".tf", ".service", ".timer", ""}
FORBIDDEN_NAMES = [
    (re.compile(r"\.ovpn$", re.I), "OpenVPN profile"),
    (re.compile(r"^(config|opnsense-config)[\w.\-]*\.xml$", re.I), "OPNsense configuration export"),
    (re.compile(r"\.(pem|key|pfx|p12|kdbx)$", re.I), "key or vault file"),
    (re.compile(r"^id_(rsa|ed25519|ecdsa)(\.pub)?$"), "SSH key"),
    (re.compile(r"\.(tfstate|tfstate\.backup)$"), "Terraform/OpenTofu state"),
    (re.compile(r"\.tfvars$"), "Terraform variable file"),
    (re.compile(r"^\.env(\..*)?$"), "environment file"),
]
CONTENT_HIGH = [
    ("private key block", re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----")),
    ("AWS access key id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}")),
    ("JWT", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("secret assignment", re.compile(
        r"(?i)\b[\w\-]*(?:password|passwd|secret|token|apikey|api_key|psk|setup[_-]?key)\s*[=:]\s*"
        r"(?!\[?REDACTED|Read-Host|ConvertTo-|Get-|<|\$\{|\$\(|\{\{|\"?\$|changeme|example|your[-_]|xxx|\*\*\*|none|null|true|false|''|\"\")"
        r"(?![\w./+\-]*\()[\"']?[A-Za-z0-9/+_\-.]{8,}")),
]
RE_IPV4 = re.compile(r"(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?![\d.])")
RE_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
RE_MAC = re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")
FRAMING = re.compile(r"(?i)\b(resume|r[eé]sum[eé]|linkedin|recruiter|hiring manager|job posting|salary|interview(?:er|s)?)\b")

DOC_NETS = [ipaddress.ip_network(n) for n in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")]
OK_PUBLIC = {"1.1.1.1", "1.0.0.1", "8.8.8.8", "8.8.4.4", "9.9.9.9"}   # well-known resolvers
OK_EMAIL_DOMAINS = {"example.com", "example.org", "example.net", "users.noreply.github.com", "anthropic.com"}


def classify_ip(text: str):
    """Return True if this dotted quad is a public address worth flagging."""
    try:
        a = ipaddress.ip_address(text)
    except ValueError:
        return False                      # 999.1.1.1 or a version number like 1.2.3.400
    if text in OK_PUBLIC or any(a in n for n in DOC_NETS):
        return False
    if a.is_private or a.is_loopback or a.is_link_local or a.is_multicast or a.is_unspecified or a.is_reserved:
        return False
    if a in ipaddress.ip_network("100.64.0.0/10"):     # CGNAT
        return False
    # netmasks and wildcard masks are not hosts
    if re.fullmatch(r"(255|254|252|248|240|224|192|128|0)(\.(255|254|252|248|240|224|192|128|0)){3}", text):
        return False
    return True


def scan_text(path: str, text: str, framing: bool):
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if "scan:ignore" in line:
            continue
        for label, rx in CONTENT_HIGH:
            if rx.search(line):
                out.append(("high", path, n, label))
        for m in RE_IPV4.finditer(line):
            if classify_ip(m.group(1)):
                out.append(("medium", path, n, f"public IPv4 {m.group(1)}"))
        for m in RE_EMAIL.finditer(line):
            if m.group(0).split("@")[1].lower() not in OK_EMAIL_DOMAINS:
                out.append(("medium", path, n, "e-mail address"))
        if RE_MAC.search(line):
            out.append(("medium", path, n, "MAC address"))
        if framing and path.endswith(".md") and FRAMING.search(line):
            out.append(("medium", path, n, f"career-framing word '{FRAMING.search(line).group(0)}'"))
    return out


def scan_tree(root: str, framing: bool = True, skip_paths=()):
    findings = []
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            for rx, label in FORBIDDEN_NAMES:
                if rx.search(name):
                    findings.append(("high", rel, 0, f"forbidden file: {label}"))
            if os.path.splitext(name)[1].lower() not in TEXT_EXT:
                continue
            if rel in skip_paths:
                continue
            try:
                with open(full, encoding="utf-8") as fh:
                    text = fh.read()
            except (UnicodeDecodeError, OSError):
                continue
            findings += scan_text(rel, text, framing)
    return findings


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Scan a repo for things that must not be published.")
    p.add_argument("root", nargs="?", default=".")
    p.add_argument("--no-framing", action="store_true", help="skip the career-framing words check")
    p.add_argument("--fail-on", choices=("high", "medium"), default="medium")
    p.add_argument("--format", choices=("text", "json"), default="text")
    p.add_argument("--skip", action="append", default=[],
                   help="repo-relative path to skip (repeatable)")
    a = p.parse_args(argv)
    findings = scan_tree(a.root, framing=not a.no_framing, skip_paths=set(a.skip))
    rank = {"high": 2, "medium": 1}
    bad = [f for f in findings if rank[f[0]] >= rank[a.fail_on]]
    if a.format == "json":
        print(json.dumps([dict(severity=s, path=pth, line=ln, what=w) for s, pth, ln, w in findings], indent=2))
    else:
        for s, pth, ln, w in findings:
            print(f"[{s.upper():6}] {pth}:{ln}  {w}")
        print(f"{len(findings)} finding(s), {len(bad)} at or above '{a.fail_on}'")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
