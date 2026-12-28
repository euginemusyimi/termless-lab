#!/usr/bin/env python3
"""eml_triage.py - first look at a suspicious e-mail saved as .eml (never opens links).

Reports, without visiting anything:
  * the From, Return-Path and Reply-To domains, and whether they disagree
  * SPF, DKIM and DMARC results from the Authentication-Results header the receiving
    server added (a result I did not get from my own mail server is only what the
    header claims, so check which server wrote it)
  * every link, with shorteners, raw-IP hosts, xn-- hosts and "text shows one site,
    link goes to another" flagged, all printed defanged
  * attachments with SHA-256 (for a hash-only lookup), double extensions and risky types
Findings are leads. A clean result does not make a message safe.
Exit code 1 if any HIGH finding. Standard library only.
"""
from __future__ import annotations

import argparse
import email
import email.policy
import hashlib
import json
import re
import sys
from email.utils import getaddresses

from ioc_tool import SHORTENERS, defang_value, host_of, _valid_ip

RISKY_EXT = {"exe", "scr", "js", "jse", "vbs", "vbe", "wsf", "hta", "lnk", "iso", "img", "bat", "cmd", "ps1",
             "jar", "msi", "dll", "docm", "xlsm", "pptm", "html", "htm", "one", "chm"}
RE_HREF = re.compile(r'(?is)<a\s[^>]*href\s*=\s*["\']?([^"\'\s>]+)["\']?[^>]*>(.*?)</a>')
RE_URL = re.compile(r"(?i)\bhttps?://[^\s<>\"'\)]+")
RE_AUTH = re.compile(r"(?i)\b(spf|dkim|dmarc)\s*=\s*([a-z]+)")


def domain_of(addr: str) -> str:
    return addr.rsplit("@", 1)[-1].strip().lower().strip(">") if "@" in addr else ""


def analyse(raw: bytes):
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    f, out = [], {}

    def add(sev, rule, detail):
        f.append(dict(severity=sev, rule=rule, detail=detail))

    def addrs(header):
        return [a for a in getaddresses([str(msg.get(header, ""))]) if a[1]]

    frm, rp, rt = addrs("From"), addrs("Return-Path"), addrs("Reply-To")
    from_name, from_addr = (frm[0] if frm else ("", ""))
    out["from"], out["return_path"], out["reply_to"] = from_addr, rp[0][1] if rp else "", rt[0][1] if rt else ""
    fd = domain_of(from_addr)
    if rt and domain_of(rt[0][1]) != fd:
        add("high", "REPLY-TO-MISMATCH", f"replies go to {rt[0][1]} but the message claims to be from {fd} (a common BEC pattern)")
    if rp and domain_of(rp[0][1]) and domain_of(rp[0][1]) != fd:
        add("medium", "RETURN-PATH-MISMATCH", f"envelope sender {rp[0][1]} differs from From domain {fd} (normal for mailing services)")
    if "@" in from_name and domain_of(from_name) != fd:
        add("high", "DISPLAY-NAME-SPOOF", f"display name contains an address ({from_name}) different from the real sender")
    auth = " ".join(str(h) for h in msg.get_all("Authentication-Results", []))
    results = {k.lower(): v.lower() for k, v in RE_AUTH.findall(auth)}
    out["auth"] = results
    if not results:
        add("medium", "NO-AUTH-RESULTS", "no Authentication-Results header: SPF, DKIM and DMARC were not recorded")
    for k in ("spf", "dkim", "dmarc"):
        if k in results and results[k] != "pass":
            add("high" if k == "dmarc" else "medium", f"{k.upper()}-{results[k].upper()}", f"{k.upper()} result was {results[k]}")
    out["received_hops"] = len(msg.get_all("Received", []))

    links, attachments = [], []
    for part in msg.walk():
        ctype = part.get_content_type()
        fn = part.get_filename()
        if fn:
            data = part.get_payload(decode=True) or b""
            attachments.append((fn, hashlib.sha256(data).hexdigest(), len(data)))
        elif ctype in ("text/plain", "text/html"):
            try:
                body = part.get_content()
            except (LookupError, UnicodeError):
                continue
            if ctype == "text/html":
                for href, text in RE_HREF.findall(body):
                    shown = RE_URL.search(re.sub(r"<[^>]+>", "", text))
                    links.append((href, shown.group(0) if shown else ""))
            links += [(u.rstrip(".,;"), "") for u in RE_URL.findall(body if ctype == "text/plain" else "")]
    seen = set()
    for href, shown in links:
        if href in seen or not href.lower().startswith(("http://", "https://")):
            continue
        seen.add(href)
        h = host_of(href)
        notes = []
        if h in SHORTENERS:
            notes.append("URL shortener")
        if _valid_ip(h):
            notes.append("raw IP address host")
        if h.split(".")[0].startswith("xn--") or any(p.startswith("xn--") for p in h.split(".")):
            notes.append("internationalised (xn--) host")
        if shown and host_of(shown) != h:
            notes.append(f"link text shows {defang_value(host_of(shown))} but goes to another host")
        if notes:
            add("high" if any("text shows" in n or "raw IP" in n for n in notes) else "medium", "SUSPICIOUS-LINK",
                f"{defang_value(href)[:100]}: {'; '.join(notes)}")
    out["links"] = [defang_value(h) for h, _ in links if h.lower().startswith("http")]
    for fn, sha, size in attachments:
        parts = fn.lower().split(".")
        if len(parts) > 2 and parts[-1] in RISKY_EXT and parts[-2] in {"pdf", "doc", "docx", "xls", "xlsx", "jpg", "png", "txt"}:
            add("high", "DOUBLE-EXTENSION", f"{fn} looks like a document but ends in .{parts[-1]}")
        elif parts[-1] in RISKY_EXT:
            add("medium", "RISKY-ATTACHMENT", f"{fn} is a type that can run or open code (.{parts[-1]})")
    out["attachments"] = [dict(name=n, sha256=s, bytes=b) for n, s, b in attachments]
    f.sort(key=lambda x: (x["severity"] != "high", x["rule"]))
    return out, f


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Triage a saved .eml file without opening links.")
    ap.add_argument("eml")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    a = ap.parse_args(argv)
    try:
        with open(a.eml, "rb") as fh:
            info, findings = analyse(fh.read())
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if a.format == "json":
        print(json.dumps(dict(info=info, findings=findings), indent=2))
    else:
        print(f"from {info['from']}  return-path {info['return_path'] or '-'}  reply-to {info['reply_to'] or '-'}")
        print(f"auth {info['auth'] or 'none recorded'}  received hops {info['received_hops']}")
        for att in info["attachments"]:
            print(f"attachment {att['name']} sha256 {att['sha256']}")
        for x in findings:
            print(f"[{x['severity'].upper():6}] {x['rule']:<22} {x['detail']}")
        if not findings:
            print("no findings (this does not make the message safe)")
    return 1 if any(x["severity"] == "high" for x in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
