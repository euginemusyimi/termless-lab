#!/usr/bin/env python3
"""A small, read-only MCP server for my lab (stdio transport, runs locally).

Tools (none of them changes anything):
  redact_text(text)            - redact secrets and identifiers from pasted text (uses redact_config.py)
  segmentation_expectations()  - return the expectations CSV I use with segmentation-check.sh
  read_note(name)              - return one file from a single notes folder (LAB_NOTES_DIR); no paths outside it

Design rules: no write tools, no shell, no network calls, a fixed folder, no secrets in the environment
of this process. Written against the MCP Python SDK 2.x (MCPServer); SDK 1.x called this class FastMCP.
Run:  LAB_NOTES_DIR=/path/to/notes LAB_EXPECTATIONS=/path/to/expectations.csv python3 lab_readonly_mcp.py
"""
import os
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from redact_config import redact

mcp = MCPServer("lab-readonly")

MAX_BYTES = 200_000


@mcp.tool()
def redact_text(text: str) -> str:
    """Redact secrets, public IPs, MAC addresses and emails from text. Returns the redacted text."""
    out, _counts = redact(text)
    return out


@mcp.tool()
def segmentation_expectations() -> str:
    """Return the expected allowed/blocked connections used to test VLAN segmentation (redacted)."""
    path = os.environ.get("LAB_EXPECTATIONS")
    if not path:
        return "LAB_EXPECTATIONS is not set."
    data = Path(path).read_text(encoding="utf-8", errors="replace")[:MAX_BYTES]
    return redact(data)[0]


@mcp.tool()
def read_note(name: str) -> str:
    """Return the text of one note file (redacted). `name` is a plain file name inside the notes folder."""
    root = os.environ.get("LAB_NOTES_DIR")
    if not root:
        return "LAB_NOTES_DIR is not set."
    base = Path(root).resolve()
    target = (base / name).resolve()
    if target.parent != base or not target.is_file():
        return "Not found (plain file names inside the notes folder only)."
    return redact(target.read_text(encoding="utf-8", errors="replace")[:MAX_BYTES])[0]


if __name__ == "__main__":
    mcp.run()
