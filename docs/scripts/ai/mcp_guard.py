#!/usr/bin/env python3
"""Policy check for MCP tool traffic (JSON-RPC 2.0 messages), for a lab proxy. Standard library only.

It does not talk to any server. It takes one message at a time and returns a decision, so a proxy
(or a test) can allow or block it. Checks:
  tools/list reply  - pin each tool definition by SHA-256; a changed definition after approval is a
                      "rug pull"; a name offered by two servers is "shadowing"; instruction-like text
                      in a description is flagged for human review.
  tools/call request - tool must be on the allowlist; arguments are checked for path traversal,
                      shell metacharacters, and for values outside the tool's allowed roots.
Every decision is appended to a hash-chained audit log (each line holds the hash of the line before).
Limits: pattern checks catch the crude cases only. The allowlist and the pinned hashes do the real work.
"""
import hashlib
import json
import re
import sys

INSTRUCTION_PATTERNS = [
    r"ignore (all |any )?(previous|prior|above) (instructions|rules)",
    r"do not (tell|inform|show) the user",
    r"\bbefore (using|calling) (this|any other) tool\b",
    r"<\s*important\s*>",
    r"read .{0,40}(\.ssh|id_rsa|\.env|passwd)",
    r"send .{0,60}to https?://",
]
SHELL_META = re.compile(r"[;&|`$<>\n]|\$\(")


def tool_hash(tool):
    """Hash of the whole definition (name, description, input schema), key order ignored."""
    return hashlib.sha256(json.dumps(tool, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def scan_description(tool):
    text = json.dumps(tool.get("description", "")) + json.dumps(tool.get("inputSchema", {}))
    return [p for p in INSTRUCTION_PATTERNS if re.search(p, text, re.I)]


class Guard:
    def __init__(self, allow, roots=None, pins=None):
        self.allow = set(allow)
        self.roots = {k: list(v) for k, v in (roots or {}).items()}  # tool -> allowed path prefixes
        self.pins = dict(pins or {})                                  # "server/tool" -> sha256
        self.owner = {}                                               # tool name -> server
        self.log = []
        self._last = "0" * 64

    def _audit(self, event, detail):
        line = json.dumps({"event": event, "detail": detail, "prev": self._last}, sort_keys=True)
        self._last = hashlib.sha256(line.encode()).hexdigest()
        self.log.append(line)

    def review_tools_list(self, server, tools):
        """Return a list of findings: (kind, tool). Empty list means nothing to review."""
        out = []
        for t in tools:
            name = t.get("name", "")
            key = f"{server}/{name}"
            h = tool_hash(t)
            if key not in self.pins:
                self.pins[key] = h
                out.append(("new-unreviewed", key))
            elif self.pins[key] != h:
                out.append(("definition-changed", key))
            if name in self.owner and self.owner[name] != server:
                out.append(("shadowing", f"{name} offered by {self.owner[name]} and {server}"))
            self.owner.setdefault(name, server)
            for p in scan_description(t):
                out.append(("instruction-like-text", f"{key}: {p}"))
        for kind, what in out:
            self._audit("review", {"kind": kind, "what": what})
        return out

    def check_call(self, msg):
        """Return (allowed, reason) for a tools/call JSON-RPC request."""
        if msg.get("method") != "tools/call":
            return True, "not a tool call"
        p = msg.get("params", {})
        name, args = p.get("name", ""), p.get("arguments", {})
        if name not in self.allow:
            return self._decide(False, name, "tool not on allowlist")
        for k, v in _walk(args):
            if not isinstance(v, str):
                continue
            if ".." in v.replace("\\", "/").split("/"):
                return self._decide(False, name, f"path traversal in {k}")
            if SHELL_META.search(v) and name not in self.roots.get("_shell_ok", []):
                return self._decide(False, name, f"shell metacharacter in {k}")
            if v.startswith(("/", "~")) and name in self.roots:
                if not any(v.startswith(r) for r in self.roots[name]):
                    return self._decide(False, name, f"path outside allowed roots in {k}")
        return self._decide(True, name, "ok")

    def _decide(self, ok, name, reason):
        self._audit("call", {"tool": name, "allowed": ok, "reason": reason})
        return ok, reason


def _walk(obj, prefix=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _walk(v, f"{prefix}{k}.")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _walk(v, f"{prefix}{i}.")
    else:
        yield prefix.rstrip("."), obj


def verify_chain(log):
    prev = "0" * 64
    for line in log:
        if json.loads(line)["prev"] != prev:
            return False
        prev = hashlib.sha256(line.encode()).hexdigest()
    return True


if __name__ == "__main__":
    # Usage: mcp_guard.py allow=tool1,tool2 < messages.jsonl   (one JSON-RPC request per line)
    allow = [a for a in (sys.argv[1].split("=", 1)[1].split(",") if len(sys.argv) > 1 else []) if a]
    g = Guard(allow)
    bad = 0
    for ln in sys.stdin:
        if ln.strip():
            ok, why = g.check_call(json.loads(ln))
            print("ALLOW" if ok else "BLOCK", why)
            bad += not ok
    sys.exit(2 if bad else 0)
