#!/usr/bin/env python3
"""vuln_priority.py - rank scanner findings by real-world risk, not by CVSS alone.

Inputs (all local files; this script makes no network calls):
  FINDINGS  CSV with columns  cve,asset,cvss,criticality[,exposure]
            criticality: high|medium|low (how much the asset matters)
            exposure:    internet|internal (default internal)
  --epss F  EPSS scores as CSV with columns cve,epss[,percentile]. The daily bulk file from
            FIRST (epss_scores-current.csv.gz) is accepted, gzipped or not; lines starting
            with '#' are skipped.
  --kev F   CISA Known Exploited Vulnerabilities, JSON (known_exploited_vulnerabilities.json)
            or CSV with a cveID column.

What the three inputs mean:
  CVSS  = how bad it could be if exploited (severity).
  EPSS  = modelled probability that it will be exploited in the next 30 days.
  KEV   = CISA has evidence it HAS been exploited in the wild.
The priority rules below are MINE and adjustable; they are a starting policy, not a standard:
  P1  in KEV, or EPSS >= --epss-high (default 0.50)
  P2  EPSS >= --epss-mid (default 0.10) on a high-criticality or internet-facing asset,
      or CVSS >= 9.0 on an internet-facing asset
  P3  CVSS >= 7.0, or EPSS >= --epss-mid
  P4  everything else
A CVE with no EPSS score is treated as UNSCORED, not as zero: it is ranked on CVSS and
criticality alone and marked so. Exit code 1 if any P1. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import re
import sys

RE_CVE = re.compile(r"^CVE-\d{4}-\d{4,7}$", re.I)
ORDER = {"P1": 0, "P2": 1, "P3": 2, "P4": 3}


def _open_text(path):
    with open(path, "rb") as fh:
        raw = fh.read()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return raw.decode("utf-8-sig")


def read_epss(path):
    lines = [ln for ln in _open_text(path).splitlines() if ln.strip() and not ln.startswith("#")]
    out = {}
    for r in csv.DictReader(io.StringIO("\n".join(lines))):
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
        try:
            out[r["cve"].upper()] = (float(r["epss"]), float(r["percentile"]) if r.get("percentile") else None)
        except (KeyError, ValueError):
            continue
    return out


def read_kev(path):
    text = _open_text(path)
    if text.lstrip().startswith("{"):
        data = json.loads(text)
        return {v["cveID"].upper() for v in data.get("vulnerabilities", []) if "cveID" in v}
    return {(r.get("cveID") or "").strip().upper() for r in csv.DictReader(io.StringIO(text)) if r.get("cveID")}


def classify(f, epss, kev, hi=0.50, mid=0.10):
    cve = f["cve"].upper()
    cvss = float(f["cvss"])
    crit = (f.get("criticality") or "medium").lower()
    inet = (f.get("exposure") or "internal").lower() == "internet"
    e = epss.get(cve) if epss is not None else None
    score = e[0] if e else None
    reasons = []
    if cve in kev:
        reasons.append("in CISA KEV (exploited in the wild)")
    if score is not None and score >= hi:
        reasons.append(f"EPSS {score:.2f} >= {hi}")
    if reasons:
        return "P1", reasons, score
    if score is not None and score >= mid and (crit == "high" or inet):
        return "P2", [f"EPSS {score:.2f} >= {mid} on a {'internet-facing' if inet else 'high-criticality'} asset"], score
    if cvss >= 9.0 and inet:
        return "P2", [f"CVSS {cvss} on an internet-facing asset"], score
    if cvss >= 7.0:
        reasons.append(f"CVSS {cvss} >= 7.0")
    if score is not None and score >= mid:
        reasons.append(f"EPSS {score:.2f} >= {mid}")
    if reasons:
        return "P3", reasons, score
    return "P4", [f"CVSS {cvss}, low exploit signals"], score


def run(findings, epss=None, kev=None, hi=0.50, mid=0.10):
    kev = kev or set()
    out, bad = [], []
    for n, f in enumerate(findings, 1):
        f = {(k or "").strip().lower(): (v or "").strip() for k, v in f.items()}
        if not RE_CVE.match(f.get("cve", "")):
            bad.append(f"row {n}: '{f.get('cve', '')}' is not a CVE id")
            continue
        try:
            float(f["cvss"])
        except (KeyError, ValueError):
            bad.append(f"row {n}: {f['cve']} has no usable cvss")
            continue
        pr, why, score = classify(f, epss, kev, hi, mid)
        unscored = epss is not None and score is None
        if epss is None or unscored:
            why = why + ["no EPSS score: ranked without it"]
        out.append(dict(priority=pr, cve=f["cve"].upper(), asset=f.get("asset", ""), cvss=float(f["cvss"]),
                        epss=score, kev=f["cve"].upper() in kev, why="; ".join(why)))
    out.sort(key=lambda r: (ORDER[r["priority"]], -(r["epss"] or 0), -r["cvss"], r["asset"]))
    # where a CVSS-only ranking would have put each finding
    by_cvss = sorted(range(len(out)), key=lambda i: -out[i]["cvss"])
    for rank, i in enumerate(by_cvss, 1):
        out[i]["cvss_rank"] = rank
    for rank, r in enumerate(out, 1):
        r["rank"] = rank
    return out, bad


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Risk-based vulnerability prioritisation.")
    ap.add_argument("findings")
    ap.add_argument("--epss")
    ap.add_argument("--kev")
    ap.add_argument("--epss-high", type=float, default=0.50)
    ap.add_argument("--epss-mid", type=float, default=0.10)
    ap.add_argument("--format", choices=("text", "json"), default="text")
    a = ap.parse_args(argv)
    try:
        with open(a.findings, newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.DictReader(fh))
        epss = read_epss(a.epss) if a.epss else None
        kev = read_kev(a.kev) if a.kev else None
    except (OSError, ValueError, KeyError, gzip.BadGzipFile) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    res, bad = run(rows, epss, kev, a.epss_high, a.epss_mid)
    if a.format == "json":
        print(json.dumps(dict(findings=res, problems=bad), indent=2))
    else:
        print(f"{len(res)} finding(s); EPSS {'loaded' if epss is not None else 'not supplied'}, KEV {'loaded' if kev is not None else 'not supplied'}")
        print(f"{'#':>2} {'pri':<3} {'cve':<16} {'asset':<12} {'cvss':>4} {'epss':>5} {'cvss#':>5}  why")
        for r in res:
            e = "-" if r["epss"] is None else f"{r['epss']:.2f}"
            print(f"{r['rank']:>2} {r['priority']:<3} {r['cve']:<16} {r['asset']:<12} {r['cvss']:>4} {e:>5} {r['cvss_rank']:>5}  {r['why']}")
        for b in bad:
            print("note:", b)
    return 1 if any(r["priority"] == "P1" for r in res) else 0


if __name__ == "__main__":
    sys.exit(main())
