import unittest
from token_broker import Broker, _b

B = lambda: Broker(b"lab-test-secret")

class BrokerTests(unittest.TestCase):
    def test_ok(self):
        b = B(); t = b.issue("agent-1", ["notes:read"], "notes-api", now=1000)
        self.assertEqual(b.verify(t, "notes-api", "notes:read", now=1100), (True, "ok"))
    def test_expires_after_5_minutes(self):
        b = B(); t = b.issue("a", ["notes:read"], "notes-api", now=1000)
        self.assertTrue(b.verify(t, "notes-api", "notes:read", now=1299)[0])
        self.assertEqual(b.verify(t, "notes-api", "notes:read", now=1300), (False, "expired"))
    def test_write_scope_refused_at_issue(self):
        with self.assertRaises(ValueError): B().issue("a", ["notes:write"], "notes-api", now=1)
    def test_wrong_audience_and_scope(self):
        b = B(); t = b.issue("a", ["notes:read"], "notes-api", now=0)
        self.assertEqual(b.verify(t, "payroll-api", "notes:read", 1), (False, "wrong audience"))
        self.assertEqual(b.verify(t, "notes-api", "logs:read", 1), (False, "scope missing"))
    def test_tamper(self):
        b = B(); h, p, s = b.issue("a", ["notes:read"], "n", now=0).split(".")
        forged = _b(b'{"aud":"n","exp":99999,"iat":0,"jti":"x","scope":["notes:read"],"sub":"a"}')
        self.assertEqual(b.verify(f"{h}.{forged}.{s}", "n", "notes:read", 1), (False, "bad signature"))
    def test_other_secret_rejected(self):
        t = B().issue("a", ["notes:read"], "n", now=0)
        self.assertEqual(Broker(b"different").verify(t, "n", "notes:read", 1), (False, "bad signature"))
    def test_revoke(self):
        b = B(); t = b.issue("a", ["notes:read"], "n", now=0); b.revoke(t)
        self.assertEqual(b.verify(t, "n", "notes:read", 1), (False, "revoked"))
    def test_alg_none_rejected(self):
        b = B(); _, p, _ = b.issue("a", ["notes:read"], "n", now=0).split(".")
        self.assertFalse(b.verify(f"{_b(b'{\"alg\":\"none\"}')}.{p}.", "n", "notes:read", 1)[0])
    def test_garbage(self):
        self.assertEqual(B().verify("not-a-token", "n", "x", 1), (False, "malformed"))

if __name__ == "__main__": unittest.main()
