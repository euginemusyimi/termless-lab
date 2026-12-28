#!/usr/bin/env python3
"""typosquat.py - generate and detect look-alike domains.

    typosquat.py generate example.com            candidate look-alikes of a domain I own
    typosquat.py check --protected mine.txt --observed seen.txt
                                                 flag observed domains that resemble a protected one

`check` reports: same name on a different top-level domain, one or two typing slips,
look-alike characters (0/o, 1/l, rn/m, Cyrillic or Greek letters), the protected name
embedded in a longer one (termless-login.com), and internationalised names (xn--).
The domain is split on its last label, with a few two-part suffixes handled
(co.uk, com.au, co.nz), so it is not a full public-suffix parser. Names it flags are
leads to look at, not proof of abuse. Defensive use on domains I own or am asked to watch.
Standard library only.
"""
from __future__ import annotations

import argparse
import sys

TWO_PART = {"co.uk", "org.uk", "ac.uk", "com.au", "net.au", "co.nz", "co.za", "com.br", "co.jp"}
KEYS = ["qwertyuiop", "asdfghjkl", "zxcvbnm"]
HOMOGLYPH = {"0": "o", "1": "l", "5": "s", "3": "e", "vv": "w", "rn": "m", "cl": "d",
             "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "і": "i", "ѕ": "s", "ј": "j", "ԁ": "d",
             "α": "a", "ο": "o", "ν": "v", "ρ": "p"}
SWAP_TLDS = ["com", "net", "org", "co", "io", "info", "biz", "xyz", "online", "cm", "om"]


def split(domain: str):
    d = domain.strip().lower().rstrip(".")
    if d.startswith("www."):
        d = d[4:]
    parts = d.split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in TWO_PART:
        return ".".join(parts[:-2]).split(".")[-1], ".".join(parts[-2:])
    if len(parts) >= 2:
        return parts[-2], parts[-1]
    return d, ""


def to_unicode(label: str) -> str:
    if label.startswith("xn--"):
        try:
            return label.encode("ascii").decode("idna")
        except (UnicodeError, ValueError):
            return label
    return label


def skeleton(label: str) -> str:
    s = to_unicode(label)
    for k in sorted(HOMOGLYPH, key=len, reverse=True):
        s = s.replace(k, HOMOGLYPH[k])
    return s


def distance(a: str, b: str) -> int:
    """Damerau-Levenshtein (optimal string alignment)."""
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            c = 0 if a[i - 1] == b[j - 1] else 1
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + c)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


def neighbours(ch: str):
    for row in KEYS:
        i = row.find(ch)
        if i >= 0:
            return [row[j] for j in (i - 1, i + 1) if 0 <= j < len(row)]
    return []


def generate(domain: str):
    name, tld = split(domain)
    out = set()
    for i in range(len(name)):
        out.add(name[:i] + name[i + 1:])                                  # omission
        out.add(name[:i] + name[i] * 2 + name[i + 1:])                    # repeat
        for n in neighbours(name[i]):
            out.add(name[:i] + n + name[i + 1:])                          # adjacent key
        if i < len(name) - 1:
            out.add(name[:i] + name[i + 1] + name[i] + name[i + 2:])      # transposition
        if 0 < i:
            out.add(name[:i] + "-" + name[i:])                            # hyphen
    for k, v in HOMOGLYPH.items():
        if v in name and k.isascii():
            out.add(name.replace(v, k, 1))
    names = {n for n in out if n and n != name and not n.startswith("-") and not n.endswith("-")}
    result = {f"{n}.{tld}" for n in names}
    result |= {f"{name}.{t}" for t in SWAP_TLDS if t != tld}
    return sorted(result)


def check(observed: str, protected: list, max_dist: int = 2):
    """Return a list of reasons (empty if nothing resembles a protected domain)."""
    oname, otld = split(observed)
    reasons = []
    if oname.startswith("xn--") or not oname.isascii():
        reasons.append("internationalised name: check for look-alike characters")
    for p in protected:
        pname, ptld = split(p)
        if (oname, otld) == (pname, ptld):
            continue
        sk = skeleton(oname)
        if oname == pname:
            reasons.append(f"same name as {p} on a different top-level domain (.{otld})")
        elif sk == pname:
            reasons.append(f"look-alike characters for {p}")
        elif len(pname) >= 5 and 0 < distance(sk, pname) <= max_dist and abs(len(sk) - len(pname)) <= max_dist:
            reasons.append(f"{distance(sk, pname)} edit(s) away from {p}")
        elif len(pname) >= 5 and pname in sk and sk != pname:
            reasons.append(f"contains {p}'s name inside a longer one")
    return reasons


def _lines(path):
    with open(path, encoding="utf-8") as fh:
        return [ln.strip() for ln in fh if ln.strip() and not ln.startswith("#")]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Look-alike domain helper.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("domain")
    c = sub.add_parser("check")
    c.add_argument("--protected", required=True, help="file: one domain per line")
    c.add_argument("--observed", required=True, help="file: domains seen in mail, DNS or proxy logs")
    c.add_argument("--max-distance", type=int, default=2)
    a = ap.parse_args(argv)
    if a.cmd == "generate":
        print("\n".join(generate(a.domain)))
        return 0
    try:
        prot, obs = _lines(a.protected), _lines(a.observed)
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    hits = 0
    for o in obs:
        for r in check(o, prot, a.max_distance):
            hits += 1
            print(f"{o.replace('.', '[.]'):<40} {r}")
    print(f"{hits} lead(s) from {len(obs)} observed domain(s)")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
