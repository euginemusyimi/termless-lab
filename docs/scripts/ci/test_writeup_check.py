import unittest
from writeup_check import check_text

GOOD = """# T
**Broke on purpose:** N
## 1. What I built
a
## 2. Why I built it
b
## 3. What broke
c
## 4. What hasn't broken
d
## 5. How I found it
```
sockstat -4 -p 67
```
## 6. How I recovered
Verified by the log.

**Follow-up action.** Add the check. Owner: me. Due: 2026-12-30.
"""


class T(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(check_text(GOOD)[0], [])

    def test_missing_section(self):
        bad = GOOD.replace("## 4. What hasn't broken\nd\n", "")
        self.assertTrue(any("sections 1-6" in p for p in check_text(bad)[0]))

    def test_no_output_block(self):
        bad = GOOD.replace("```\nsockstat -4 -p 67\n```", "I looked at it.")
        self.assertTrue(any("section 5" in p for p in check_text(bad)[0]))

    def test_not_saved_is_accepted(self):
        ok = GOOD.replace("```\nsockstat -4 -p 67\n```", "Output not saved.")
        self.assertEqual(check_text(ok)[0], [])

    def test_no_verification_word(self):
        bad = GOOD.replace("Verified by the log.", "I fixed it.")
        self.assertTrue(any("section 6" in p for p in check_text(bad)[0]))

    def test_two_followups_or_no_owner(self):
        bad = GOOD + "\n**Follow-up action.** Another. Owner: me. Due: soon.\n"
        self.assertTrue(any("exactly one" in p for p in check_text(bad)[0]))
        bad2 = GOOD.replace("Owner: me. ", "")
        self.assertTrue(any("Owner" in p for p in check_text(bad2)[0]))

    def test_broke_on_purpose_required(self):
        bad = GOOD.replace("**Broke on purpose:** N\n", "")
        self.assertTrue(any("Broke on purpose" in p for p in check_text(bad)[0]))

    def test_long_note_not_failure(self):
        long = GOOD + ("word " * 900)
        problems, notes = check_text(long)
        self.assertEqual(problems, [])
        self.assertTrue(notes)


if __name__ == "__main__":
    unittest.main()
