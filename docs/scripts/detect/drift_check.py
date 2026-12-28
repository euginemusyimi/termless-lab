#!/usr/bin/env python3
"""drift_check.py - compare what is there now with a known-good baseline.

    drift_check.py devices --inventory inv.csv --seen seen.csv
        inv.csv  mac,name[,ip]       the devices I expect
        seen.csv mac,ip[,hostname]   DHCP leases or an ARP table export
        -> unknown devices, two devices on one address, a known device on a new address
    drift_check.py ports --baseline before.xml --current now.xml
        two Nmap XML files (nmap -oX) -> new hosts, new open ports, ports that closed
    drift_check.py files create --root DIR --manifest m.json [--exclude NAME ...]
    drift_check.py files verify --root DIR --manifest m.json
        SHA-256 manifest of a folder -> modified, new and missing files

A manifest kept on the same machine proves little, because whoever changes the files can
change the manifest. Print its own hash (create does) and keep that somewhere else.
Exit code 1 if any HIGH finding. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
import xml.etree.ElementTree as ET


def norm_mac(m: str) -> str:
    return re.sub(r"[^0-9a-f]", "", (m or "").lower())


def pretty_mac(m: str) -> str:
    return ":".join(m[i:i + 2] for i in range(0, 12, 2))


# ---------------------------------------------------------------- devices
def devices(inventory, seen):
    known = {norm_mac(r["mac"]): r for r in inventory if norm_mac(r.get("mac", ""))}
    f, by_ip = [], {}
    for r in seen:
        mac, ip = norm_mac(r.get("mac", "")), (r.get("ip") or "").strip()
        if not mac:
            continue
        by_ip.setdefault(ip, set()).add(mac)
        if mac not in known:
            f.append(("high", "UNKNOWN-DEVICE", f"{pretty_mac(mac)} at {ip} ({r.get('hostname') or 'no name'}) is not in the inventory"))
        elif known[mac].get("ip") and known[mac]["ip"].strip() != ip:
            f.append(("low", "ADDRESS-CHANGED", f"{known[mac].get('name')} ({pretty_mac(mac)}) expected at {known[mac]['ip']}, seen at {ip}"))
    for ip, macs in sorted(by_ip.items()):
        if ip and len(macs) > 1:
            f.append(("high", "DUPLICATE-IP", f"{ip} is claimed by {', '.join(pretty_mac(m) for m in sorted(macs))}"))
    return f


# ---------------------------------------------------------------- ports
def read_nmap(path):
    with open(path, "rb") as fh:
        data = fh.read()
    if b"<!ENTITY" in data:
        raise ValueError("refusing XML with entity declarations")
    root = ET.fromstring(data)
    result = {}
    for h in root.iter("host"):
        addr = next((a.get("addr") for a in h.findall("address") if a.get("addrtype") in ("ipv4", "ipv6")), None)
        if not addr:
            continue
        ports = set()
        for p in h.iter("port"):
            st = p.find("state")
            if st is not None and st.get("state") == "open":
                ports.add((p.get("protocol"), int(p.get("portid"))))
        result[addr] = ports
    return result


def ports(before, now):
    f = []
    for host in sorted(now):
        if host not in before:
            f.append(("medium", "NEW-HOST", f"{host} was not in the baseline (open: {_fmt(now[host]) or 'none'})"))
            continue
        for p in sorted(now[host] - before[host]):
            f.append(("high", "NEW-OPEN-PORT", f"{host} now has {p[0]}/{p[1]} open"))
        for p in sorted(before[host] - now[host]):
            f.append(("low", "PORT-CLOSED", f"{host} no longer has {p[0]}/{p[1]} open"))
    for host in sorted(set(before) - set(now)):
        f.append(("low", "HOST-MISSING", f"{host} was in the baseline and is not in this scan"))
    return f


def _fmt(s):
    return ", ".join(f"{a}/{b}" for a, b in sorted(s))


# ---------------------------------------------------------------- files
def hash_tree(root, exclude=()):
    out = {}
    for dp, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in exclude)
        for n in sorted(files):
            full = os.path.join(dp, n)
            if n in exclude or os.path.islink(full):
                continue
            h = hashlib.sha256()
            with open(full, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    h.update(chunk)
            out[os.path.relpath(full, root).replace(os.sep, "/")] = dict(sha256=h.hexdigest(), bytes=os.path.getsize(full))
    return out


def verify(manifest, now):
    f = []
    for p in sorted(manifest):
        if p not in now:
            f.append(("high", "FILE-MISSING", p))
        elif now[p]["sha256"] != manifest[p]["sha256"]:
            f.append(("high", "FILE-MODIFIED", f"{p} ({manifest[p]['bytes']} -> {now[p]['bytes']} bytes)"))
    for p in sorted(set(now) - set(manifest)):
        f.append(("medium", "FILE-NEW", p))
    return f


def _csv(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items()} for r in csv.DictReader(fh)]


def report(findings):
    order = {"high": 0, "medium": 1, "low": 2}
    for s, r, d in sorted(findings, key=lambda x: (order[x[0]], x[1])):
        print(f"[{s.upper():6}] {r:<16} {d}")
    if not findings:
        print("no drift")
    return 1 if any(s == "high" for s, _, _ in findings) else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Baseline drift checks.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("devices")
    d.add_argument("--inventory", required=True)
    d.add_argument("--seen", required=True)
    p = sub.add_parser("ports")
    p.add_argument("--baseline", required=True)
    p.add_argument("--current", required=True)
    fl = sub.add_parser("files")
    fl.add_argument("action", choices=("create", "verify"))
    fl.add_argument("--root", required=True)
    fl.add_argument("--manifest", required=True)
    fl.add_argument("--exclude", nargs="*", default=[])
    a = ap.parse_args(argv)
    try:
        if a.cmd == "devices":
            return report(devices(_csv(a.inventory), _csv(a.seen)))
        if a.cmd == "ports":
            return report(ports(read_nmap(a.baseline), read_nmap(a.current)))
        tree = hash_tree(a.root, set(a.exclude))
        if a.action == "create":
            blob = json.dumps(tree, indent=1, sort_keys=True).encode()
            with open(a.manifest, "wb") as fh:
                fh.write(blob)
            print(f"manifest of {len(tree)} file(s) written; its own SHA-256 is {hashlib.sha256(blob).hexdigest()}")
            print("record that hash somewhere other than this machine")
            return 0
        with open(a.manifest, encoding="utf-8") as fh:
            return report(verify(json.load(fh), tree))
    except (OSError, ET.ParseError, ValueError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
