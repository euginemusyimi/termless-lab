#!/usr/bin/env python3
"""Swap SSN-like and card-like values for placeholder tokens before text goes to a model, and put
them back afterwards. Standard library only. Made-up data only in tests.

- Card numbers are matched as 13-19 digits (spaces or dashes allowed) and must pass the Luhn check,
  so ordinary long numbers are left alone.
- SSN-like values are matched as 3-2-4 digits. The pattern is a format match, not proof of an SSN.
- Tokens are deterministic: UUIDv5-style from an HMAC of the value under a local key, so the same
  value always maps to the same token inside one key's lifetime. Rotate the key and tokens change.
- The vault (token -> value) stays on my side. Restore replaces only tokens the vault knows.
- Every swap and restore is appended to a hash-chained audit log that never stores the value itself.
This is a lab sketch. It is not format-preserving encryption, and it is not a compliance control.
"""
import hashlib
import hmac
import json
import re
import uuid

CARD = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
SSN = re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")
TOKEN = re.compile(r"\[\[(?:SSN|CARD)-[0-9a-f-]{36}\]\]")


def luhn_ok(digits):
    s, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d > 4 else d * 2
        s += d
        alt = not alt
    return s % 10 == 0


class Swapper:
    def __init__(self, key: bytes):
        self.key = key
        self.vault = {}
        self.log = []
        self._last = "0" * 64

    def _tok(self, kind, value):
        h = hmac.new(self.key, f"{kind}:{value}".encode(), hashlib.sha256).digest()
        return f"[[{kind}-{uuid.UUID(bytes=h[:16], version=5)}]]"

    def _audit(self, action, token):
        line = json.dumps({"action": action, "token": token, "prev": self._last}, sort_keys=True)
        self._last = hashlib.sha256(line.encode()).hexdigest()
        self.log.append(line)

    def swap(self, text):
        def card(m):
            digits = re.sub(r"\D", "", m.group())
            if not (13 <= len(digits) <= 19 and luhn_ok(digits)):
                return m.group()
            t = self._tok("CARD", digits)
            self.vault[t] = m.group()
            self._audit("swap", t)
            return t

        def ssn(m):
            t = self._tok("SSN", m.group())
            self.vault[t] = m.group()
            self._audit("swap", t)
            return t

        return SSN.sub(ssn, CARD.sub(card, text))

    def restore(self, text):
        def back(m):
            t = m.group()
            if t in self.vault:
                self._audit("restore", t)
                return self.vault[t]
            self._audit("unknown-token", t)
            return t
        return TOKEN.sub(back, text)


def verify_chain(log):
    prev = "0" * 64
    for line in log:
        if json.loads(line)["prev"] != prev:
            return False
        prev = hashlib.sha256(line.encode()).hexdigest()
    return True
