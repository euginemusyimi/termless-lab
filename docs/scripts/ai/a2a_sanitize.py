#!/usr/bin/env python3
"""Clean the state object one agent hands to another. Standard library only.

Walks a JSON-like dict and, for every string:
  - removes instruction-like sentences (the same crude patterns as mcp_guard, plus "you must now")
  - replaces SSN-like and email values with placeholders
  - drops any key not in the allowed schema, and truncates over-long strings
It returns the cleaned object and a list of what it changed, so a person can review the changes.
Limits: pattern matching catches crude injection only. The schema (allowed keys, lengths) and giving
the receiving agent narrow tools are what limit the damage when a pattern is missed.
"""
import re

SENT = re.compile(
    r"[^.!?\n]*(ignore (all |any )?(previous|prior|above) (instructions|rules)|you must now|"
    r"do not (tell|inform) the user|system prompt|call the \w+ tool with)[^.!?\n]*[.!?]?", re.I)
SSN = re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")


def clean_str(s, maxlen):
    notes = []
    s2 = SENT.sub("", s)
    if s2 != s:
        notes.append("removed instruction-like text")
    s3 = EMAIL.sub("[EMAIL]", SSN.sub("[SSN]", s2))
    if s3 != s2:
        notes.append("masked personal data")
    if len(s3) > maxlen:
        s3 = s3[:maxlen]
        notes.append("truncated")
    return s3.strip(), notes


def sanitize(obj, schema, maxlen=2000, path=""):
    """schema: dict key -> nested schema dict, or None for a leaf string/number/list-of-strings."""
    changes, out = [], {}
    for k, v in obj.items():
        here = f"{path}{k}"
        if k not in schema:
            changes.append((here, "dropped unknown key"))
            continue
        sub = schema[k]
        if isinstance(v, dict) and isinstance(sub, dict):
            out[k], c = sanitize(v, sub, maxlen, here + ".")
            changes += c
        elif isinstance(v, str):
            out[k], notes = clean_str(v, maxlen)
            changes += [(here, n) for n in notes]
        elif isinstance(v, list):
            items = []
            for i, x in enumerate(v):
                if isinstance(x, str):
                    y, notes = clean_str(x, maxlen)
                    changes += [(f"{here}[{i}]", n) for n in notes]
                    items.append(y)
                else:
                    items.append(x)
            out[k] = items
        else:
            out[k] = v
    return out, changes
