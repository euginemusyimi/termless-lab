import unittest
from pii_swap import Swapper, luhn_ok, verify_chain

KEY = b"test-key-not-real"
CARD = "4111 1111 1111 1111"      # well-known test number
SSN = "123-45-6789"                # made up

class SwapTests(unittest.TestCase):
    def test_luhn(self):
        self.assertTrue(luhn_ok("4111111111111111")); self.assertFalse(luhn_ok("4111111111111112"))
    def test_roundtrip(self):
        s = Swapper(KEY); text = f"Card {CARD}, SSN {SSN}, thanks."
        out = s.swap(text)
        self.assertNotIn("4111", out); self.assertNotIn(SSN, out)
        self.assertEqual(s.restore(out), text)
    def test_deterministic(self):
        a, b = Swapper(KEY), Swapper(KEY)
        self.assertEqual(a.swap(SSN), b.swap(SSN))
        self.assertNotEqual(a.swap(SSN), Swapper(b"other").swap(SSN))
    def test_non_card_number_left_alone(self):
        s = Swapper(KEY); self.assertEqual(s.swap("order 1234567890123456"), "order 1234567890123456")
    def test_unknown_token_not_restored(self):
        s = Swapper(KEY); fake = "[[SSN-" + "0" * 8 + "-0000-5000-8000-" + "0" * 12 + "]]"
        self.assertEqual(s.restore(fake), fake); self.assertIn("unknown-token", s.log[-1])
    def test_log_never_holds_values(self):
        s = Swapper(KEY); s.restore(s.swap(f"{CARD} {SSN}"))
        joined = "".join(s.log); self.assertNotIn("4111", joined); self.assertNotIn("6789", joined)
    def test_chain_detects_edit(self):
        s = Swapper(KEY); s.swap(SSN); s.swap(CARD); self.assertTrue(verify_chain(s.log))
        s.log[0] = s.log[0].replace("swap", "xxxx"); self.assertFalse(verify_chain(s.log))
    def test_same_value_twice_same_token(self):
        s = Swapper(KEY); o = s.swap(f"{SSN} and {SSN}"); t = o.split(" and ")
        self.assertEqual(t[0], t[1])

if __name__ == "__main__": unittest.main()
