#!/usr/bin/env python3
"""ai_output_check.py - check an AI-written summary against the evidence it was given.

    ai_output_check.py --evidence logs.txt --summary ai_summary.txt [--prompt prompt.txt]

AI assistants can state things the evidence does not support (a "hallucination"). This does
two mechanical checks. It does not judge whether the AI's conclusion is right.
  1. Grounding: every IP address, domain, URL, e-mail address, hash and CVE id in the SUMMARY
     must also appear in the EVIDENCE. Anything that does not is listed as UNSUPPORTED and
     needs a human to find its source or strike it out. Values are compared after un-defanging.
  2. Exposure: with --prompt, the text I sent to the AI is scanned for secret-looking content
     (private key blocks, API-key and token shapes, password assignments, e-mail addresses)
     so I notice before data leaves. A clean result is not a guarantee.
Exit code 1 if anything is unsupported or exposed. Standard library only.
"""
from __future__ import annotations

import argparse
import re
import sys

from ioc_tool import extract

SECRET_PATTERNS = [
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("AWS access key id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("bearer or API token", re.compile(r"(?i)\b(bearer|api[_-]?key|token)\b\s*[:=]?\s*[A-Za-z0-9._\-]{24,}")),
    ("password assignment", re.compile(r"(?i)\b(password|passwd|secret)\b\s*[:=]\s*(?!\s*(?:<|\{|\*+|\$))\S{4,}")),
    ("e-mail address", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+\b")),
]


def flat(res):
    s = set()
    for k in ("urls", "domains", "ips", "emails", "cves"):
        s |= {v.lower() for v in res[k]}
    for vals in res["hashes"].values():
        s |= {v.lower() for v in vals}
    return s


def grounding(evidence: str, summary: str):
    ev_text = evidence.lower()
    have = flat(extract(evidence))
    out = []
    for v in sorted(flat(extract(summary))):
        if v not in have and v not in ev_text:
            out.append(v)
    return out


def exposure(prompt: str):
    hits = []
    for n, line in enumerate(prompt.splitlines(), 1):
        for label, rx in SECRET_PATTERNS:
            if rx.search(line):
                hits.append((n, label))
    return hits


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Check AI output against evidence.")
    ap.add_argument("--evidence", required=True)
    ap.add_argument("--summary", required=True)
    ap.add_argument("--prompt")
    a = ap.parse_args(argv)
    try:
        rd = lambda p: open(p, encoding="utf-8", errors="replace").read()
        ev, sm = rd(a.evidence), rd(a.summary)
        pr = rd(a.prompt) if a.prompt else None
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    un = grounding(ev, sm)
    ex = exposure(pr) if pr is not None else []
    for v in un:
        print(f"UNSUPPORTED  {v.replace('.', '[.]')}  appears in the summary but not in the evidence")
    for n, label in ex:
        print(f"EXPOSED      prompt line {n}: {label}")
    if not un and not ex:
        print("every indicator in the summary appears in the evidence" + ("; prompt scan clean" if pr is not None else ""))
    print("this does not check that the AI's reasoning is right")
    return 1 if un or ex else 0


if __name__ == "__main__":
    sys.exit(main())
