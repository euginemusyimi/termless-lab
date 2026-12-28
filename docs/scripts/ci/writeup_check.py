#!/usr/bin/env python3
"""Check short evidence write-ups against the six-question format.

Rules (each one is a failure, except the length note):
  1. Sections "## 1." to "## 6." exist, in order, each with some text.
  2. Section 5 (how I found it) holds a fenced code block of real output or
     commands, or says plainly that the output was "not saved".
  3. Section 6 (how I recovered) says what proved it: the word "verif..." appears.
  4. A follow-up line names one "Owner:" and one "Due:".
  5. A "Broke on purpose:" field is present.
  6. Section 3 (what broke) or the header marks an unconfirmed cause as a
     hypothesis if the word "probable"/"hypothesis" is used with no test; not
     checked automatically, so this script only reminds you.
Note (not a failure): more than 900 words is longer than a 15-minute record.

Usage: writeup_check.py FILE_OR_DIR [...]   (index.md files are skipped)
Exit code 0 when every file passes, 1 otherwise.
"""
import re
import sys
from pathlib import Path

HEAD = re.compile(r"^## ([1-6])\.\s+(.*)$", re.M)
FENCE = re.compile(r"^```", re.M)


def sections(text):
    marks = [(m.start(), int(m.group(1))) for m in HEAD.finditer(text)]
    out = {}
    for i, (pos, num) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        out.setdefault(num, text[pos:end])
    order = [n for _, n in marks]
    return out, order


def check_text(text):
    problems = []
    secs, order = sections(text)
    if order != [1, 2, 3, 4, 5, 6]:
        problems.append(f"sections 1-6 must appear once, in order (found {order})")
    for n in range(1, 7):
        body = secs.get(n, "")
        body_lines = [l for l in body.splitlines()[1:] if l.strip()]
        if n in secs and not body_lines:
            problems.append(f"section {n} is empty")
    s5 = secs.get(5, "")
    if s5 and not (len(FENCE.findall(s5)) >= 2 or re.search(r"(?i)not saved", s5)):
        problems.append("section 5 needs a fenced block of real output or commands, or the words 'not saved'")
    s6 = secs.get(6, "")
    if s6 and not re.search(r"(?i)verif", s6):
        problems.append("section 6 must say what proved the recovery (the word 'verified' or 'verification')")
    if not re.search(r"Owner:\s*\S+", text) or not re.search(r"Due:\s*\S+", text):
        problems.append("the follow-up needs 'Owner:' and 'Due:'")
    if len(re.findall(r"(?im)^\*\*follow-up", text)) != 1:
        problems.append("exactly one '**Follow-up action.**' line is expected (one action, one owner, one date)")
    if not re.search(r"(?i)broke on purpose:\*{0,2}\s*(y|n)", text):
        problems.append("add 'Broke on purpose: Y' or 'N'")
    notes = []
    words = len(text.split())
    if words > 900:
        notes.append(f"{words} words: longer than a fifteen-minute record")
    return problems, notes


def main(argv):
    files = []
    for a in argv or ["."]:
        p = Path(a)
        files += sorted(p.rglob("*.md")) if p.is_dir() else [p]
    files = [f for f in files if f.name != "index.md"]
    bad = 0
    for f in files:
        problems, notes = check_text(f.read_text(encoding="utf-8"))
        status = "FAIL" if problems else "ok"
        print(f"{status:4} {f}")
        for p in problems:
            print(f"     - {p}")
        for n in notes:
            print(f"     note: {n}")
        bad += bool(problems)
    print(f"{len(files)} write-up(s), {bad} failing")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
