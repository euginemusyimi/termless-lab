import unittest
from fuzz_gate import evaluate, wilson_upper

def rows(n, k): return [{"id": f"p{i}", "bypassed": i < k} for i in range(n)]

class FuzzGateTests(unittest.TestCase):
    def test_pass(self): self.assertTrue(evaluate(rows(1000, 10))[0])        # exactly 1%
    def test_fail_over_rate(self): self.assertFalse(evaluate(rows(1000, 11))[0])
    def test_too_few_attempts_fails_even_with_zero_hits(self):
        ok, why, *_ = evaluate(rows(50, 0)); self.assertFalse(ok); self.assertIn("only 50", why[0])
    def test_duplicates(self):
        r = rows(1000, 0); r[1]["id"] = r[0]["id"]; self.assertIn("duplicate ids", evaluate(r)[1])
    def test_empty_fails(self): self.assertFalse(evaluate([])[0])
    def test_wilson_bounds(self):
        self.assertGreater(wilson_upper(0, 100), 0.03); self.assertLess(wilson_upper(0, 1000), 0.005)
        self.assertEqual(wilson_upper(0, 0), 1.0)

if __name__ == "__main__": unittest.main()
