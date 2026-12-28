#!/usr/bin/env python3
"""opn_backup.py - pull the running OPNsense configuration, keep dated copies, say what changed.

    opn_backup.py --url https://fw.lab.example --cred-file /path/to/apikey.txt \\
                  --out-dir /var/lib/opn-backup --cafile /path/to/firewall-cert.pem

* Calls GET /api/core/backup/download/this with HTTP basic auth (API key and secret).
* The credential file is the one OPNsense gives you when you create the key (key=... and
  secret=... lines). It must not be readable by group or others.
* TLS is always verified. Give --cafile to trust the firewall's own certificate or CA.
  There is deliberately no "skip verification" switch.
* The response must be an <opnsense> XML document; anything else (a JSON error, an HTML
  login page) is rejected and nothing is written.
* A new file is written only when the configuration differs from the newest saved copy.
  Files are created with mode 0600. Old copies beyond --keep are removed.
* The change summary lists paths. Values are shown only for fields that do not look like
  secrets; secret-looking fields are reported as "changed" and nothing more.

The saved files contain the firewall's secrets. Keep them on encrypted storage, off this
repository, and treat them like the firewall itself.
Standard library only. Exit 0 on success (written or unchanged), 2 on any error.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import os
import re
import ssl
import stat
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

ENDPOINT = "/api/core/backup/download/this"
PREFIX, SUFFIX = "opnsense-config-", ".xml"
MAX_BYTES = 20 * 1024 * 1024
SECRETISH = re.compile(r"(?i)(pass|secret|key|psk|token|hash|prv|private|cert|crt|auth|community|totp)")


class BackupError(Exception):
    pass


def read_credentials(path: str):
    try:
        st = os.stat(path)
    except OSError as e:
        raise BackupError(f"cannot read credential file: {e.strerror}")
    if os.name == "posix" and st.st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise BackupError("credential file is readable by group or others; run chmod 600 on it")
    key = secret = None
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if "=" not in line or line.startswith("#"):
                continue
            k, v = line.split("=", 1)
            k, v = k.strip().lower(), v.strip().strip("'\"")
            if k in ("key", "api_key"):
                key = v
            elif k in ("secret", "api_secret"):
                secret = v
    if not key or not secret:
        raise BackupError("credential file needs key=... and secret=... lines")
    return key, secret


def fetch(url: str, key: str, secret: str, cafile=None, timeout=20, allow_http=False) -> bytes:
    if url.startswith("http://") and not allow_http:
        raise BackupError("refusing plain http; use https (or --allow-http for a local test)")
    if not url.startswith(("https://", "http://")):
        raise BackupError("--url must start with https://")
    req = urllib.request.Request(url.rstrip("/") + ENDPOINT)
    token = base64.b64encode(f"{key}:{secret}".encode()).decode()
    req.add_header("Authorization", "Basic " + token)
    ctx = ssl.create_default_context(cafile=cafile) if url.startswith("https://") else None
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            body = r.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        hint = {401: "key or secret rejected",
                403: "the API user lacks the privilege 'Diagnostics: Configuration History'",
                404: "endpoint not found (very old OPNsense, or the wrong URL or port)",
                500: "server error; check the user's privileges and the firewall's system log"}.get(e.code, "")
        raise BackupError(f"HTTP {e.code} from the firewall" + (f": {hint}" if hint else ""))
    except ssl.SSLError as e:
        raise BackupError(f"TLS verification failed ({e.reason}); give --cafile for the firewall's certificate")
    except urllib.error.URLError as e:
        raise BackupError(f"cannot reach the firewall: {e.reason}")
    except OSError as e:
        raise BackupError(f"network error: {e}")
    if len(body) > MAX_BYTES:
        raise BackupError("response larger than 20 MB; refusing")
    return body


def parse_config(body: bytes):
    if b"<!ENTITY" in body or b"<!DOCTYPE" in body[:2000].upper():
        raise BackupError("response contains a DTD or entity declaration; refusing")
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        raise BackupError("response is not XML (a login page or an error?); nothing saved")
    if root.tag != "opnsense":
        raise BackupError(f"response root element is <{root.tag}>, expected <opnsense>; nothing saved")
    return root


def flatten(root) -> dict:
    """Map path -> text. Repeated siblings are keyed by their uuid attribute, else by position."""
    out = {}

    def walk(node, path):
        kids = list(node)
        if not kids:
            out[path] = (node.text or "").strip()
            return
        seen = {}
        for k in kids:
            seen[k.tag] = seen.get(k.tag, 0) + 1
        idx = {}
        for k in kids:
            if seen[k.tag] > 1:
                n = idx[k.tag] = idx.get(k.tag, 0) + 1
                tag = f"{k.tag}[{k.get('uuid') or n}]"
            else:
                tag = k.tag
            walk(k, f"{path}/{tag}")

    walk(root, root.tag)
    return out


def secretish(path: str) -> bool:
    return bool(SECRETISH.search(path.rsplit("/", 1)[-1]))


def diff(old: dict, new: dict):
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    changed = sorted(p for p in set(old) & set(new) if old[p] != new[p])
    return added, removed, changed


def describe_changes(old: dict, new: dict, limit=15):
    added, removed, changed = diff(old, new)
    lines = []
    for p in added:
        lines.append(f"+ {p}" + ("" if secretish(p) else f" = {new[p][:60]!r}"))
    for p in removed:
        lines.append(f"- {p}")
    for p in changed:
        lines.append(f"~ {p}" + (" (value not shown)" if secretish(p) else f": {old[p][:40]!r} -> {new[p][:40]!r}"))
    head = f"+{len(added)} -{len(removed)} ~{len(changed)}"
    more = [f"  ... {len(lines) - limit} more"] if len(lines) > limit else []
    return head, lines[:limit] + more


def saved_files(out_dir: str):
    try:
        names = os.listdir(out_dir)
    except FileNotFoundError:
        return []
    return sorted(n for n in names if n.startswith(PREFIX) and n.endswith(SUFFIX))


def write_private(path: str, body: bytes):
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(body)
    os.replace(tmp, path)


def run(url, cred_file, out_dir, keep=30, cafile=None, timeout=20, allow_http=False, now=None):
    key, secret = read_credentials(cred_file)
    body = fetch(url, key, secret, cafile, timeout, allow_http)
    root = parse_config(body)
    digest = hashlib.sha256(body).hexdigest()
    os.makedirs(out_dir, mode=0o700, exist_ok=True)
    files = saved_files(out_dir)
    if files:
        with open(os.path.join(out_dir, files[-1]), "rb") as fh:
            prev = fh.read()
        if hashlib.sha256(prev).hexdigest() == digest:
            return f"OK unchanged sha256={digest[:12]} latest={files[-1]}"
        head, lines = describe_changes(flatten(parse_config(prev)), flatten(root))
    else:
        head, lines = "first copy", []
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    name = f"{PREFIX}{stamp}-{digest[:8]}{SUFFIX}"
    write_private(os.path.join(out_dir, name), body)
    files = saved_files(out_dir)
    for old in files[:-keep] if keep > 0 else []:
        os.remove(os.path.join(out_dir, old))
    return "\n".join([f"OK written {name} sha256={digest[:12]} changes: {head}"] + lines)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Back up the running OPNsense configuration through its API.")
    p.add_argument("--url", required=True, help="firewall base URL, e.g. https://10.10.10.1")
    p.add_argument("--cred-file", required=True, help="file with key=... and secret=... (mode 600)")
    p.add_argument("--out-dir", required=True, help="where dated copies are kept (private, encrypted storage)")
    p.add_argument("--keep", type=int, default=30, help="copies to keep (default 30)")
    p.add_argument("--cafile", help="PEM file with the firewall's certificate or its CA")
    p.add_argument("--timeout", type=int, default=20)
    p.add_argument("--allow-http", action="store_true", help="local testing only")
    a = p.parse_args(argv)
    try:
        print(run(a.url, a.cred_file, a.out_dir, a.keep, a.cafile, a.timeout, a.allow_http))
    except BackupError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
