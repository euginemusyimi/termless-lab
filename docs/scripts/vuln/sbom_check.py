#!/usr/bin/env python3
"""sbom_check.py - inspect a software bill of materials (CycloneDX JSON or SPDX JSON).

    sbom_check.py audit  SBOM.json              how complete is it?
    sbom_check.py find   SBOM.json NAME         which components match NAME?
    sbom_check.py affected SBOM.json AFFECTED.csv   which components are on a vulnerable list?

audit checks the 17 data fields in the 2026 SBOM Minimum Elements (CISA with NSA, FBI and
partner agencies, published 29 July 2026, which replaced the 2021 NTIA baseline):
  SBOM:      author, author signature, data format name and version, generation context,
             timestamp, tool name, tool version, SBOM version
  component: name, version, producer, identifiers, hash algorithm and value, license,
             dependency relationship
HOW I MAP THOSE FIELDS TO THE FORMATS IS MY OWN READING, not an official crosswalk; where
a field has no obvious home I say "not checkable". Presence is not correctness: a field can
be present and wrong. An SBOM also does not say which vulnerabilities are exploitable.

affected.csv has columns name,version[,cve]. Matching is exact on name (case-insensitive,
also against the package URL name) and version; it is a lookup aid, not a scanner. Use a
scanner such as Grype for real vulnerability matching. Exit code 1 if audit finds missing
SBOM-level fields, or if affected finds a match. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from urllib.parse import unquote

SBOM_FIELDS = ["SBOM Author", "SBOM Author Signature", "SBOM Data Format Name", "SBOM Data Format Version",
               "SBOM Generation Context", "SBOM Timestamp", "SBOM Tool Name", "SBOM Tool Version", "SBOM Version"]
COMP_FIELDS = ["Component Name", "Component Version", "Component Producer", "Component Identifiers",
               "Component Hash Algorithm", "Component Hash Value", "Component License",
               "Component Dependency Relationship"]


def load(path):
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    if not isinstance(doc, dict):
        raise ValueError("not a JSON object")
    if doc.get("bomFormat") == "CycloneDX":
        return "CycloneDX", doc
    if "spdxVersion" in doc:
        return "SPDX", doc
    raise ValueError("not CycloneDX JSON (no bomFormat) or SPDX JSON (no spdxVersion)")


def _tools_cdx(meta):
    t = meta.get("tools")
    if isinstance(t, dict):
        t = (t.get("components") or []) + (t.get("services") or [])
    return [x for x in (t or []) if isinstance(x, dict)]


def sbom_level(fmt, doc):
    r = {}
    if fmt == "CycloneDX":
        m = doc.get("metadata") or {}
        tools = _tools_cdx(m)
        r["SBOM Author"] = bool(m.get("authors") or m.get("manufacturer") or m.get("manufacture"))
        r["SBOM Author Signature"] = "signature" in doc
        r["SBOM Data Format Name"] = bool(doc.get("bomFormat"))
        r["SBOM Data Format Version"] = bool(doc.get("specVersion"))
        r["SBOM Generation Context"] = bool(m.get("lifecycles"))
        r["SBOM Timestamp"] = bool(m.get("timestamp"))
        r["SBOM Tool Name"] = any(t.get("name") for t in tools)
        r["SBOM Tool Version"] = any(t.get("version") for t in tools)
        r["SBOM Version"] = "version" in doc
    else:
        ci = doc.get("creationInfo") or {}
        creators = ci.get("creators") or []
        r["SBOM Author"] = any(c.split(":", 1)[0] in ("Person", "Organization") for c in creators)
        r["SBOM Author Signature"] = None   # SPDX JSON has no standard in-document signature field
        r["SBOM Data Format Name"] = bool(doc.get("spdxVersion"))
        r["SBOM Data Format Version"] = bool(doc.get("spdxVersion"))
        r["SBOM Generation Context"] = None  # not checkable without a convention
        r["SBOM Timestamp"] = bool(ci.get("created"))
        tool = [c for c in creators if c.startswith("Tool:")]
        r["SBOM Tool Name"] = bool(tool)
        r["SBOM Tool Version"] = any("-" in c.split(":", 1)[1] for c in tool)  # "Tool: name-version" convention
        r["SBOM Version"] = None
    return r


def components(fmt, doc):
    out = []
    if fmt == "CycloneDX":
        deps = {d.get("ref"): d.get("dependsOn") for d in doc.get("dependencies") or [] if isinstance(d, dict)}
        seen_dep_doc = "dependencies" in doc

        def walk(cs):
            for c in cs or []:
                if not isinstance(c, dict):
                    continue
                hs = [h for h in c.get("hashes") or [] if isinstance(h, dict)]
                out.append(dict(
                    name=c.get("name") or "", version=c.get("version") or "", purl=c.get("purl") or "",
                    f={"Component Name": bool(c.get("name")), "Component Version": bool(c.get("version")),
                       "Component Producer": bool((c.get("supplier") or {}).get("name") or c.get("publisher") or c.get("author")),
                       "Component Identifiers": bool(c.get("purl") or c.get("cpe") or c.get("swid")),
                       "Component Hash Algorithm": any(h.get("alg") for h in hs),
                       "Component Hash Value": any(h.get("content") for h in hs),
                       "Component License": bool(c.get("licenses")),
                       "Component Dependency Relationship": seen_dep_doc and (c.get("bom-ref") in deps)}))
                walk(c.get("components"))
        walk(doc.get("components"))
    else:
        rel_from = {r.get("spdxElementId") for r in doc.get("relationships") or [] if isinstance(r, dict)}
        rel_to = {r.get("relatedSpdxElement") for r in doc.get("relationships") or [] if isinstance(r, dict)}
        for p in doc.get("packages") or []:
            refs = [r for r in p.get("externalRefs") or [] if isinstance(r, dict)]
            cks = [c for c in p.get("checksums") or [] if isinstance(c, dict)]
            purl = next((r.get("referenceLocator", "") for r in refs if r.get("referenceType") == "purl"), "")
            lic = [p.get("licenseConcluded"), p.get("licenseDeclared")]
            sid = p.get("SPDXID")
            out.append(dict(
                name=p.get("name") or "", version=p.get("versionInfo") or "", purl=purl,
                f={"Component Name": bool(p.get("name")), "Component Version": bool(p.get("versionInfo")),
                   "Component Producer": bool(p.get("supplier") and p.get("supplier") != "NOASSERTION"),
                   "Component Identifiers": bool(refs),
                   "Component Hash Algorithm": any(c.get("algorithm") for c in cks),
                   "Component Hash Value": any(c.get("checksumValue") for c in cks),
                   "Component License": any(x and x not in ("NOASSERTION", "NONE") for x in lic),
                   "Component Dependency Relationship": sid in rel_from or sid in rel_to}))
    return out


def audit(fmt, doc):
    sb, comps = sbom_level(fmt, doc), components(fmt, doc)
    n = len(comps)
    cov = {k: (sum(1 for c in comps if c["f"][k]) if n else 0) for k in COMP_FIELDS}
    return sb, cov, n


def find(comps, name):
    n = name.lower()
    return [c for c in comps if n in c["name"].lower() or n in unquote(c["purl"]).lower()]


def purl_name(purl):
    body = unquote(purl).split("?")[0].split("#")[0]
    body = body.split(":", 1)[-1] if body.startswith("pkg:") else body
    tail = body.split("/", 1)[-1]
    return tail.rsplit("@", 1)[0].lower() if tail else ""


def affected(comps, rows):
    hits = []
    for r in rows:
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
        nm, ver = r.get("name", "").lower(), r.get("version", "")
        for c in comps:
            if ver and c["version"] == ver and nm in (c["name"].lower(), purl_name(c["purl"]).split("/")[-1], purl_name(c["purl"])):
                hits.append(dict(component=c["name"], version=c["version"], cve=r.get("cve", "")))
    return hits


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="SBOM inspection.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("audit").add_argument("sbom")
    f = sub.add_parser("find"); f.add_argument("sbom"); f.add_argument("name")
    a_ = sub.add_parser("affected"); a_.add_argument("sbom"); a_.add_argument("affected_csv")
    a = ap.parse_args(argv)
    try:
        fmt, doc = load(a.sbom)
        comps = components(fmt, doc)
        if a.cmd == "audit":
            sb, cov, n = audit(fmt, doc)
            print(f"{fmt} with {n} component(s)")
            miss = 0
            for k in SBOM_FIELDS:
                v = sb[k]
                print(f"  {'present' if v else 'not checkable' if v is None else 'MISSING':<13} {k}")
                miss += v is False
            for k in COMP_FIELDS:
                pct = 0 if not n else round(100 * cov[k] / n)
                print(f"  {cov[k]:>3}/{n:<3} {pct:>3}%   {k}")
            print("presence only: a field can be present and wrong")
            return 1 if miss else 0
        if a.cmd == "find":
            hits = find(comps, a.name)
            for c in hits:
                print(f"{c['name']} {c['version']}  {c['purl']}")
            print(f"{len(hits)} match(es)")
            return 0
        with open(a.affected_csv, newline="", encoding="utf-8-sig") as fh:
            hits = affected(comps, list(csv.DictReader(fh)))
        for h in hits:
            print(f"AFFECTED {h['component']} {h['version']} {h['cve']}")
        print(f"{len(hits)} affected component(s)")
        return 1 if hits else 0
    except (OSError, ValueError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
