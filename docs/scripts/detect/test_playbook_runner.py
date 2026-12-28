import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
import playbook_runner as m

PB = {"never_block": ["203.0.113.250"],
      "rules": [{"match": {"rule": "BRUTE-FORCE", "min_severity": "medium"}, "actions": ["ticket", "block_ip", "propose_disable_user"]}]}

def alert(i="A1", ip="203.0.113.9", sev="high", rule="BRUTE-FORCE"):
    return dict(id=i, rule=rule, severity=sev, src_ip=ip, user="alice", host="srv01")

def outcomes(audit):
    return {(e["action"], e["outcome"]) for e in audit}

class T(unittest.TestCase):
    def test_default_is_propose_only(self):
        with tempfile.TemporaryDirectory() as d:
            a = m.run([alert()], PB, d)
            self.assertIn(("block_ip", "proposed"), outcomes(a))
            with open(os.path.join(d, "blocklist.txt")) as fh:
                self.assertNotIn("203.0.113.9", fh.read())
    def test_approve_adds_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            m.run([alert()], PB, d, approve_block=True)
            a = m.run([alert()], PB, d, approve_block=True)
            self.assertIn(("block_ip", "already-listed"), outcomes(a))
            with open(os.path.join(d, "blocklist.txt")) as fh:
                self.assertEqual(fh.read().count("203.0.113.9"), 1)
    def test_internal_never_blocked_even_when_approved(self):
        for ip in ("10.10.20.1", "192.168.1.5", "172.16.4.4", "127.0.0.1", "169.254.1.1", "::1", "fe80::1", "not-an-ip"):
            with tempfile.TemporaryDirectory() as d:
                a = m.run([alert(ip=ip)], PB, d, approve_block=True)
                self.assertIn(("block_ip", "refused"), outcomes(a), ip)
    def test_documentation_range_is_external(self):
        self.assertFalse(m.is_internal("198.51.100.7"))
    def test_never_block_list(self):
        with tempfile.TemporaryDirectory() as d:
            a = m.run([alert(ip="203.0.113.250")], PB, d, approve_block=True)
            self.assertIn(("block_ip", "refused"), outcomes(a))
    def test_severity_threshold_and_no_match(self):
        with tempfile.TemporaryDirectory() as d:
            a = m.run([alert(sev="low"), alert(i="A2", rule="OTHER")], PB, d)
            self.assertEqual({e["outcome"] for e in a}, {"no-playbook"})
    def test_disable_user_never_executes(self):
        with tempfile.TemporaryDirectory() as d:
            a = m.run([alert()], PB, d, approve_block=True)
            self.assertIn(("propose_disable_user", "proposed"), outcomes(a))
    def test_unsafe_alert_id_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            a = m.run([alert(i="../../etc/x")], PB, d)
            self.assertEqual(outcomes(a), {("-", "skipped")})
            self.assertEqual(os.listdir(os.path.join(d, "tickets")), [])
    def test_ticket_and_audit_written(self):
        with tempfile.TemporaryDirectory() as d:
            m.run([alert()], PB, d)
            self.assertTrue(os.path.exists(os.path.join(d, "tickets", "A1.md")))
            with open(os.path.join(d, "audit.jsonl")) as fh:
                self.assertTrue(all(json.loads(x) for x in fh))
    def test_bad_playbook(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): m.run([], {"rules": [{"actions": ["format_disk"]}]}, d)
            with self.assertRaises(ValueError): m.run([], {"rules": [], "never_block": ["nope"]}, d)
    def test_cli_sample(self):
        here = os.path.dirname(__file__)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(m.main(["--alerts", os.path.join(here, "samples", "alerts.sample.jsonl"),
                                     "--playbook", os.path.join(here, "samples", "playbook.sample.json"), "--out", d]), 0)
        self.assertEqual(m.main(["--alerts", "/none", "--playbook", "/none", "--out", "/tmp/x"]), 2)

if __name__ == "__main__":
    unittest.main()
