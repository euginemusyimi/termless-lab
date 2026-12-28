import unittest
from agent_audit import analyse

POL = {"support-1": {"resources": ["tickets", "kb"], "max_per_minute": 3}}
def ev(ts, res, a="support-1"): return {"ts": ts, "agent": a, "tool": "x", "resource": res}

class AuditTests(unittest.TestCase):
    def test_normal(self): self.assertEqual(analyse([ev(0, "tickets"), ev(10, "kb")], POL), [])
    def test_payroll_flagged_and_revoked(self):
        gone = []
        f = analyse([ev(0, "tickets"), ev(5, "payroll"), ev(6, "tickets")], POL, revoke=gone.append)
        self.assertEqual([x[2] for x in f], ["OUT_OF_SCOPE", "AFTER_REVOKE"]); self.assertEqual(gone, ["support-1"])
    def test_rate(self):
        f = analyse([ev(i, "kb") for i in range(5)], POL); self.assertEqual(f[0][2], "RATE")
    def test_rate_window_slides(self):
        self.assertEqual(analyse([ev(0, "kb"), ev(1, "kb"), ev(2, "kb"), ev(70, "kb")], POL), [])
    def test_unknown_agent(self): self.assertEqual(analyse([ev(0, "kb", "ghost")], POL)[0][2], "UNKNOWN_AGENT")
    def test_unsorted_input(self):
        f = analyse([ev(9, "payroll"), ev(1, "kb")], POL); self.assertEqual(f[0][0], 9)
    def test_other_agent_unaffected(self):
        pol = dict(POL, **{"b": {"resources": ["kb"], "max_per_minute": 9}})
        f = analyse([ev(0, "payroll"), ev(1, "kb", "b")], pol); self.assertEqual(len(f), 1)

if __name__ == "__main__": unittest.main()
