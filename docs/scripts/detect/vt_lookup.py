#!/usr/bin/env python3
"""vt_lookup.py - look up file HASHES on VirusTotal. It never uploads anything.

    vt_lookup.py --cred-file ~/.vt-key  <sha256|sha1|md5> [more hashes ...]

* Only a hash is sent. Uploading a file shares it with VirusTotal's community, so I do
  not upload anything that is not already public.
* The free public API allows 4 requests a minute and 500 a day and is for non-commercial
  use. The script waits --delay seconds (default 16) between lookups.
* "Not found" means VirusTotal has never seen that hash. It is not a clean verdict.
* A detection count is a reputation signal. A few engines flagging a file, or none
  flagging a new one, settles nothing by itself.
* The key file holds the key on one line (or apikey=...) and must be mode 600.
Exit codes: 0 looked up, 1 at least one hash had malicious detections, 2 error.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import ssl
import stat
import sys
import time
import urllib.error
import urllib.request

BASE = "https://www.virustotal.com/api/v3"
RE_HASH = re.compile(r"^(?:[a-fA-F0-9]{32}|[a-fA-F0-9]{40}|[a-fA-F0-9]{64})$")


class VTError(Exception):
    pass


def read_key(path: str) -> str:
    try:
        st = os.stat(path)
    except OSError as e:
        raise VTError(f"cannot read key file: {e.strerror}")
    if os.name == "posix" and st.st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise VTError("key file is readable by group or others; run chmod 600 on it")
    with open(path, encoding="utf-8") as fh:
        txt = fh.read().strip()
    key = txt.split("=", 1)[1].strip().strip("'\"") if "=" in txt else txt
    if not re.fullmatch(r"[A-Za-z0-9]{32,128}", key):
        raise VTError("key file does not contain a plausible API key")
    return key


def lookup(h: str, key: str, base=BASE, timeout=20, allow_http=False):
    if not RE_HASH.match(h):
        raise VTError(f"'{h}' is not an MD5, SHA-1 or SHA-256 hash")
    if base.startswith("http://") and not allow_http:
        raise VTError("refusing plain http")
    req = urllib.request.Request(f"{base}/files/{h.lower()}", headers={"x-apikey": key, "accept": "application/json"})
    ctx = ssl.create_default_context() if base.startswith("https://") else None
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            data = json.loads(r.read(5_000_000))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return dict(hash=h.lower(), found=False)
        hint = {401: "key rejected", 403: "key not allowed to do this", 429: "rate or daily quota exceeded; stop and wait"}.get(e.code, "")
        raise VTError(f"HTTP {e.code} from VirusTotal" + (f": {hint}" if hint else ""))
    except urllib.error.URLError as e:
        raise VTError(f"cannot reach VirusTotal: {e.reason}")
    except ValueError:
        raise VTError("response was not JSON")
    attrs = (data.get("data") or {}).get("attributes") or {}
    stats = attrs.get("last_analysis_stats") or {}
    return dict(hash=h.lower(), found=True, name=attrs.get("meaningful_name") or "", type=attrs.get("type_description") or "",
                malicious=int(stats.get("malicious", 0)), suspicious=int(stats.get("suspicious", 0)),
                harmless=int(stats.get("harmless", 0)), undetected=int(stats.get("undetected", 0)))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Hash-only VirusTotal lookups.")
    ap.add_argument("hashes", nargs="+")
    ap.add_argument("--cred-file", required=True)
    ap.add_argument("--delay", type=float, default=16.0, help="seconds between lookups (free API: 4 a minute)")
    ap.add_argument("--base-url", default=BASE)
    ap.add_argument("--allow-http", action="store_true", help="local testing only")
    a = ap.parse_args(argv)
    bad = False
    try:
        key = read_key(a.cred_file)
        for i, h in enumerate(a.hashes):
            if i and a.delay > 0:
                time.sleep(a.delay)
            r = lookup(h, key, a.base_url, allow_http=a.allow_http)
            if not r["found"]:
                print(f"{r['hash']}  not found: VirusTotal has not seen it (not a clean verdict)")
                continue
            total = r["malicious"] + r["suspicious"] + r["harmless"] + r["undetected"]
            print(f"{r['hash']}  malicious {r['malicious']}  suspicious {r['suspicious']}  of {total} engines  {r['type']} {r['name']}".rstrip())
            bad = bad or r["malicious"] > 0
    except VTError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
