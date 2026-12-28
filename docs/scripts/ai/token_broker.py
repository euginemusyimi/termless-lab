#!/usr/bin/env python3
"""A tiny identity broker for an agent: short-lived, scoped, read-only tokens. Standard library only.

Tokens are HS256-signed JWT-shaped strings (header.payload.signature, base64url) made with hmac.
Claims: sub (agent id), scope (list like "notes:read"), aud (the one service it is for), iat, exp, jti.
Rules the verifier enforces: signature, expiry (default 300 s), audience, scope must be on the
read-only allowlist at issue time, and a revoked jti is refused. The clock is passed in so tests
need no sleeping. Limits: one shared secret, so the broker and every verifier can mint tokens.
A real design uses asymmetric keys or workload identity (SPIFFE/SPIRE, cloud managed identity).
"""
import base64
import hashlib
import hmac
import json
import uuid

READ_ONLY = {"notes:read", "metrics:read", "logs:read"}


def _b(x):
    return base64.urlsafe_b64encode(x).rstrip(b"=").decode()


def _unb(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


class Broker:
    def __init__(self, secret: bytes, ttl=300):
        self.secret, self.ttl, self.revoked = secret, ttl, set()

    def _sig(self, signing_input):
        return _b(hmac.new(self.secret, signing_input.encode(), hashlib.sha256).digest())

    def issue(self, agent, scopes, audience, now):
        bad = [s for s in scopes if s not in READ_ONLY]
        if bad:
            raise ValueError(f"scope not allowed: {bad}")
        claims = {"sub": agent, "scope": sorted(scopes), "aud": audience,
                  "iat": now, "exp": now + self.ttl, "jti": str(uuid.uuid4())}
        head = _b(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
        body = _b(json.dumps(claims, separators=(",", ":"), sort_keys=True).encode())
        return f"{head}.{body}.{self._sig(head + '.' + body)}"

    def verify(self, token, audience, need_scope, now):
        """Return (ok, reason)."""
        try:
            head, body, sig = token.split(".")
            if json.loads(_unb(head)).get("alg") != "HS256":
                return False, "bad alg"
            if not hmac.compare_digest(sig, self._sig(head + "." + body)):
                return False, "bad signature"
            c = json.loads(_unb(body))
        except Exception:
            return False, "malformed"
        if now >= c["exp"]:
            return False, "expired"
        if c["aud"] != audience:
            return False, "wrong audience"
        if need_scope not in c["scope"]:
            return False, "scope missing"
        if c["jti"] in self.revoked:
            return False, "revoked"
        return True, "ok"

    def revoke(self, token):
        self.revoked.add(json.loads(_unb(token.split(".")[1]))["jti"])
