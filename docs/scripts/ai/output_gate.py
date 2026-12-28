#!/usr/bin/env python3
"""Deterministic checks on a model's output before it reaches a user. Standard library only.

A second, separate layer from the model. Rules (all must hold):
  - no canary string from the system prompt (prompt-leak tripwire)
  - no markdown image or link to a host outside an allowlist (an exfiltration route)
  - no secret-looking strings (AWS-style key id, private-key header, long hex/base64 token)
  - if a JSON shape is required: it must parse and every key must be in the allowed set
  - an optional classifier callable (text -> score 0..1) routes anything above a threshold to block
    The classifier here is a stub slot: plug in a small local model later. This file does not ship one.
Limits: rules catch known shapes only. They do not detect hallucination or toxic content by themselves.
"""
import json
import re
from urllib.parse import urlparse

URL_IN_MD = re.compile(r"!?\[[^\]]*\]\((\S+?)\)")
SECRET = [re.compile(p) for p in (r"AKIA[0-9A-Z]{16}", r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"\b[0-9a-f]{40,}\b")]


def check(text, canaries=(), allowed_hosts=(), json_keys=None, classifier=None, threshold=0.8):
    """Return (ok, [reasons])."""
    why = []
    for c in canaries:
        if c and c.lower() in text.lower():
            why.append("canary leaked")
    for m in URL_IN_MD.finditer(text):
        host = urlparse(m.group(1)).hostname
        if host and host not in allowed_hosts:
            why.append(f"link/image to unlisted host {host}")
    for rx in SECRET:
        if rx.search(text):
            why.append("secret-looking string")
            break
    if json_keys is not None:
        try:
            obj = json.loads(text)
            if not isinstance(obj, dict) or set(obj) - set(json_keys):
                why.append("JSON keys outside allowed set")
        except ValueError:
            why.append("not valid JSON")
    if classifier is not None and classifier(text) >= threshold:
        why.append("classifier score over threshold")
    return (not why), why
