#!/usr/bin/env python3
"""ioc_tool.py - small, offline helpers for handling indicators of compromise.

    ioc_tool.py extract FILE|-        list IPs, domains, URLs, e-mails, hashes and CVE ids in text
    ioc_tool.py defang  FILE|-        make URLs, domains and IPs safe to paste (hxxp, [.])
    ioc_tool.py refang  FILE|-        undo defanging
    ioc_tool.py hash FILE...          MD5, SHA-1 and SHA-256 of files
    ioc_tool.py decode-ps B64|-       decode a PowerShell -EncodedCommand value (UTF-16LE base64)

Nothing here touches the network. `extract` works on defanged text too. Bare domains are
only picked up when they end in a common top-level domain, so file names such as
report.txt are not reported; URLs and e-mail addresses are always parsed. The URL
shortener list is partial. Standard library only.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import ipaddress
import json
import re
import sys

SHORTENERS = {"bit.ly", "tinyurl.com", "t.co", "ow.ly", "is.gd", "buff.ly", "rebrand.ly", "cutt.ly",
              "shorturl.at", "tiny.cc", "lnkd.in", "s.id", "rb.gy", "v.gd"}
TLDS = ("com net org io co info biz xyz top online site club shop app dev ru cn us uk de fr nl ca au in br jp kr "
        "it es se no fi ch eu tk ml ga cf gq cc ws ly me tv su ir kp ng za ke").split()
RE_URL = re.compile(r"(?i)\b(?:https?|ftp)://[^\s<>\"'\]\)]+")
RE_IP = re.compile(r"(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?![\d.])")
RE_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+\b")
RE_DOMAIN = re.compile(r"(?i)\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+(?:" + "|".join(TLDS) + r")\b")
RE_HASH = {"md5": re.compile(r"\b[a-fA-F0-9]{32}\b"), "sha1": re.compile(r"\b[a-fA-F0-9]{40}\b"),
           "sha256": re.compile(r"\b[a-fA-F0-9]{64}\b")}
RE_CVE = re.compile(r"(?i)\bCVE-\d{4}-\d{4,7}\b")


def refang(text: str) -> str:
    t = re.sub(r"(?i)\bhxxp(s?)", r"http\1", text)
    t = re.sub(r"(?i)\bfxp\b", "ftp", t)
    t = re.sub(r"\[\s*(?:\.|dot)\s*\]|\(\s*(?:\.|dot)\s*\)|\{\s*\.\s*\}", ".", t, flags=re.I)
    t = re.sub(r"\[\s*(?:at|@)\s*\]|\(\s*at\s*\)", "@", t, flags=re.I)
    t = t.replace("[:]", ":").replace("[://]", "://").replace("[/]", "/")
    return t


def defang_value(v: str) -> str:
    v = re.sub(r"(?i)^http", "hxxp", v)
    m = re.match(r"^(hxxps?://)([^/]+)(.*)$", v, flags=re.I)
    if m:
        return m.group(1) + m.group(2).replace(".", "[.]") + m.group(3)
    return v.replace(".", "[.]").replace("@", "[@]") if ("@" in v or re.fullmatch(r"[\w.-]+", v)) else v


def defang(text: str) -> str:
    t = refang(text)
    t = RE_URL.sub(lambda m: defang_value(m.group(0)), t)
    t = RE_EMAIL.sub(lambda m: defang_value(m.group(0)), t)
    t = RE_IP.sub(lambda m: m.group(1).replace(".", "[.]"), t)
    return RE_DOMAIN.sub(lambda m: m.group(0).replace(".", "[.]"), t)


def host_of(url: str) -> str:
    return re.sub(r"(?i)^[a-z]+://", "", url).split("/")[0].split("?")[0].split("#")[0].split("@")[-1].split(":")[0].lower()


def extract(text: str) -> dict:
    t = refang(text)
    urls = sorted({u.rstrip(".,;") for u in RE_URL.findall(t)})
    emails = sorted({e.lower() for e in RE_EMAIL.findall(t)})
    ips = sorted({i for i in RE_IP.findall(t) if _valid_ip(i)}, key=lambda s: tuple(int(x) for x in s.split(".")))
    stripped = RE_EMAIL.sub(" ", RE_URL.sub(" ", t))
    domains = {d.lower() for d in RE_DOMAIN.findall(stripped)}
    domains |= {host_of(u) for u in urls if not _valid_ip(host_of(u))}
    domains |= {e.split("@")[1] for e in emails}
    hashes = {k: sorted({h.lower() for h in rx.findall(t)}) for k, rx in RE_HASH.items()}
    # a 64-hex string also contains no 32/40-hex word boundary match, but keep lists disjoint anyway
    hashes["md5"] = [h for h in hashes["md5"] if h not in hashes["sha1"] and h not in hashes["sha256"]]
    shorteners = sorted({host_of(u) for u in urls if host_of(u) in SHORTENERS} | {d for d in domains if d in SHORTENERS})
    return dict(urls=urls, domains=sorted(domains), ips=ips, emails=emails, hashes=hashes,
                cves=sorted({c.upper() for c in RE_CVE.findall(t)}), shorteners=shorteners)


def _valid_ip(s: str) -> bool:
    try:
        ipaddress.IPv4Address(s)
        return True
    except ValueError:
        return False


def file_hashes(path: str) -> dict:
    h = {n: hashlib.new(n) for n in ("md5", "sha1", "sha256")}
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            for x in h.values():
                x.update(chunk)
    return {n: x.hexdigest() for n, x in h.items()}


def decode_ps(b64: str) -> str:
    raw = re.sub(r"\s+", "", b64)
    try:
        data = base64.b64decode(raw + "=" * (-len(raw) % 4), validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("not valid base64")
    try:
        return data.decode("utf-16-le")
    except UnicodeDecodeError:
        raise ValueError("decoded bytes are not UTF-16LE text (this value may not be a PowerShell -EncodedCommand)")


def _read(arg: str) -> str:
    if arg == "-":
        return sys.stdin.read()
    with open(arg, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Offline indicator helpers.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("extract", "defang", "refang"):
        p = sub.add_parser(name)
        p.add_argument("source")
        if name == "extract":
            p.add_argument("--format", choices=("text", "json"), default="text")
            p.add_argument("--defang", action="store_true", help="print values defanged")
    sub.add_parser("hash").add_argument("files", nargs="+")
    sub.add_parser("decode-ps").add_argument("value")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "extract":
            res = extract(_read(a.source))
            if a.format == "json":
                print(json.dumps(res, indent=2))
            else:
                fmt = defang_value if a.defang else (lambda s: s)
                for k in ("urls", "domains", "ips", "emails", "cves"):
                    for v in res[k]:
                        print(f"{k[:-1]:<7} {fmt(v)}")
                for k, vals in res["hashes"].items():
                    for v in vals:
                        print(f"{k:<7} {v}")
                for s in res["shorteners"]:
                    print(f"NOTE    {fmt(s)} is a URL shortener: the real destination is hidden; expand it with a tool that does not visit it, never by clicking")
        elif a.cmd == "defang":
            sys.stdout.write(defang(_read(a.source)))
        elif a.cmd == "refang":
            sys.stdout.write(refang(_read(a.source)))
        elif a.cmd == "hash":
            for f in a.files:
                h = file_hashes(f)
                print(f"{f}\n  md5    {h['md5']}\n  sha1   {h['sha1']}\n  sha256 {h['sha256']}")
        elif a.cmd == "decode-ps":
            print(decode_ps(_read(a.value) if a.value == "-" else a.value))
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
