import unittest
from model_card import render, screen

OK = {"name": "notes-helper", "owner": "me", "purpose": "summarise my lab notes", "model": "local-7b",
      "data_sources": ["notes folder"], "tools": [{"name": "read_note", "access": "read"}],
      "human_review": True, "logging": True, "personal_data": False, "affects_people": False}

class CardTests(unittest.TestCase):
    def test_renders(self):
        md = render(OK); self.assertIn("# Model card (draft): notes-helper", md); self.assertIn("none raised", md)
    def test_missing_field_fails(self):
        r = dict(OK); del r["owner"]
        with self.assertRaises(ValueError) as c: render(r)
        self.assertIn("owner", str(c.exception))
    def test_flags(self):
        r = dict(OK, personal_data=True, affects_people=True, human_review=False, logging=False,
                 tools=[{"name": "send_mail", "access": "write"}])
        self.assertEqual(len(screen(r)), 5)
    def test_empty_string_counts_as_missing(self):
        with self.assertRaises(ValueError): render(dict(OK, purpose=""))
    def test_not_a_legal_claim(self):
        self.assertIn("not a legal classification", render(OK))

if __name__ == "__main__": unittest.main()
