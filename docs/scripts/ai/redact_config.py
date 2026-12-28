#!/usr/bin/env python3
"""Redact secrets and identifiers from a config or log before it goes to any cloud AI tool.

Usage:
    python3 redact_config.py < input.txt > redacted.txt
    python3 redact_config.py input.txt > redacted.txt

A summary of what was replaced goes to stderr (counts only, never the values).
This reduces risk; it does not remove it. I still read the output before sharing it,
and anything that holds private keys (for example a firewall config export) stays local.
"""
import re
import sys
from collections import Counter

# XML/JSON-ish field names whose value is a secret (OPNsense config.xml style tags).
SECRET_TAGS = [
    "password", "passwd", "secret", "pre-shared-key", "psk", "prv", "apikey", "api_key",
    "apisecret", "api_secret", "authtoken", "token", "bcrypt-hash", "sha512-hash",
    "privatekey", "private-key", "community",
]

RULES = []  # (category, compiled regex, replacement)


def rule(category, pattern, repl, flags=0):
    RULES.append((category, re.compile(pattern, flags), repl))


# PEM blocks (private keys, certificates) are removed whole.
rule("pem-block", r"-----BEGIN [A-Z ]+-----.*?-----END [A-Z ]+-----", "[REDACTED-PEM-BLOCK]", re.S)

# Known token shapes.
rule("api-key", r"\bsk-ant-[A-Za-z0-9_\-]{10,}", "[REDACTED-API-KEY]")
rule("api-key", r"\bsk-[A-Za-z0-9_\-]{20,}", "[REDACTED-API-KEY]")
rule("api-key", r"\bgh[pousr]_[A-Za-z0-9]{20,}", "[REDACTED-API-KEY]")
rule("api-key", r"\bAKIA[0-9A-Z]{16}\b", "[REDACTED-API-KEY]")
rule("bearer", r"(?i)\bBearer\s+[A-Za-z0-9._\-]{16,}", "Bearer [REDACTED]")

# XML tags: <password>value</password>
for tag in SECRET_TAGS:
    rule("secret-field", r"(<%s>)[^<]+(</%s>)" % (re.escape(tag), re.escape(tag)),
         r"\1[REDACTED]\2", re.I)

# key=value / key: value style (shell, YAML, ini, Cisco-like lines).
rule("secret-field",
     r"(?im)^(\s*(?:[\w\-]*(?:password|passwd|secret|token|apikey|api_key|psk|community)[\w\-]*)\s*[=:]\s*)\S.*$",
     r"\1[REDACTED]")

# Same idea in the middle of a line: "... password: value", "token=value".
rule("secret-field",
     r"(?i)\b((?:[\w\-]*(?:password|passwd|secret|token|apikey|api_key|psk)[\w\-]*)\s*[=:]\s*)(?!\[REDACTED)[^\s,;\"'<>]+",
     r"\1[REDACTED]")

# Cisco IOS style: password 7 XXXX, secret 5 XXXX, enable secret ..., snmp-server community ..., key ...
rule("secret-field", r"(?im)\b((?:enable\s+)?(?:password|secret)\s+\d\s+)\S+", r"\1[REDACTED]")
rule("secret-field", r"(?im)\b(snmp-server\s+community\s+)\S+", r"\1[REDACTED]")
rule("secret-field", r"(?im)\b(username\s+\S+\s+(?:privilege\s+\d+\s+)?(?:password|secret)\s+(?:\d\s+)?)\S+", r"\1[REDACTED]")
rule("secret-field", r"(?im)^(\s*(?:key|key-string|pre-shared-key)\s+(?:\d\s+)?)\S+", r"\1[REDACTED]")

# Identifiers.
rule("email", r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b", "[EMAIL]")
rule("mac", r"\b(?:[0-9A-Fa-f]{2}[:\-]){5}[0-9A-Fa-f]{2}\b", "[MAC]")
rule("mac", r"\b(?:[0-9A-Fa-f]{4}\.){2}[0-9A-Fa-f]{4}\b", "[MAC]")
rule("uuid", r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b", "[UUID]")

IPV4 = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")


def is_private(ip):
    a, b, *_ = (int(x) for x in ip.split("."))
    return (a == 10 or (a == 172 and 16 <= b <= 31) or (a == 192 and b == 168)
            or a == 127 or (a == 169 and b == 254) or a == 0 or ip == "255.255.255.255"
            or a >= 224)  # multicast/reserved and masks


def redact(text):
    counts = Counter()
    for category, rx, repl in RULES:
        text, n = rx.subn(repl, text)
        if n:
            counts[category] += n

    def ip_sub(m):
        ip = m.group(0)
        if is_private(ip) or re.fullmatch(r"(?:255|254|252|248|240|224|192|128|0)(?:\.(?:255|254|252|248|240|224|192|128|0)){3}", ip):
            return ip
        counts["public-ip"] += 1
        return "[PUBLIC-IP]"

    text = IPV4.sub(ip_sub, text)
    return text, counts


def main():
    data = open(sys.argv[1], encoding="utf-8", errors="replace").read() if len(sys.argv) > 1 else sys.stdin.read()
    out, counts = redact(data)
    sys.stdout.write(out)
    summary = ", ".join("%s=%d" % (k, v) for k, v in sorted(counts.items())) or "nothing replaced"
    sys.stderr.write("redact_config: %s\n" % summary)


if __name__ == "__main__":
    main()
