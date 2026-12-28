#!/usr/bin/env python3
"""crosslink_check.py - find plan pages that are not connected to the others.

    crosslink_check.py [DOCS_DIR]        default: docs

For every page in DOCS_DIR/plans it counts links to other plan pages. Reports:
  NO-INBOUND   no other plan links to this page (nobody can find it from a related topic)
  NO-OUTBOUND  this page links to no other plan
Both are warnings about structure, not proof the links are good. Exit code 1 if any page has
no inbound link. Standard library only.
"""
from __future__ import annotations

import os
import re
import sys

RE_LINK = re.compile(r"\]\(([^)#\s]+\.md)(?:#[^)]*)?\)")


def analyse(plans_dir):
    pages = sorted(f for f in os.listdir(plans_dir) if f.endswith(".md") and f != "index.md")
    out, inn = {p: set() for p in pages}, {p: set() for p in pages}
    for p in pages:
        with open(os.path.join(plans_dir, p), encoding="utf-8") as fh:
            text = fh.read()
        for target in RE_LINK.findall(text):
            t = os.path.normpath(target)
            if t in pages and t != p:
                out[p].add(t)
                inn[t].add(p)
    return pages, out, inn


def main(argv=None) -> int:
    docs = (argv or sys.argv[1:] or ["docs"])[0]
    plans = os.path.join(docs, "plans")
    if not os.path.isdir(plans):
        print(f"error: {plans} not found", file=sys.stderr)
        return 2
    pages, out, inn = analyse(plans)
    bad = 0
    for p in pages:
        if not inn[p]:
            print(f"NO-INBOUND   {p}"); bad += 1
        if not out[p]:
            print(f"NO-OUTBOUND  {p}")
    print(f"{len(pages)} plan page(s); {sum(len(v) for v in out.values())} cross-links")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
