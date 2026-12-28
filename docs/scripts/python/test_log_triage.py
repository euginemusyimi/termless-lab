import io
import os
import unittest

import log_triage as lt

HERE = os.path.dirname(os.path.abspath(__file__))
AUTH = os.path.join(HERE, "samples", "auth.sample.log")
WIN = os.path.join(HERE, "samples", "win-4625.sample.csv")


def rules(findings, ip=None):
    return {(f["rule"], f["ip"]) for f in findings if ip is None or f["ip"] == ip}


class TestParsing(unittest.TestCase):
    def test_iso_and_syslog_both_parse(self):
        iso = "2026-11-20T03:12:10+00:00 h sshd[1]: Failed password for root from 203.0.113.1 port 22 ssh2"
        sysl = "Nov 20 03:12:10 h sshd[1]: Failed password for invalid user bob from 203.0.113.2 port 22 ssh2"
        ev = list(lt.parse_auth_log([iso, sysl], 2026))
        self.assertEqual([e.ip for e in ev], ["203.0.113.1", "203.0.113.2"])
        self.assertEqual(ev[1].user, "bob")  # 'invalid user' prefix is stripped
        self.assertEqual(ev[0].when, ev[1].when)

    def test_noise_ignored(self):
        junk = ["CRON[1]: session opened", "Nov 20 03:12:10 h sshd[1]: Connection closed by 203.0.113.9"]
        self.assertEqual(list(lt.parse_auth_log(junk, 2026)), [])

    def test_timezone_normalised_to_utc(self):
        a = "2026-11-20T03:00:00-05:00 h sshd[1]: Accepted publickey for u from 10.0.0.1 port 1 ssh2"
        (e,) = lt.parse_auth_log([a], 2026)
        self.assertEqual(e.when.hour, 8)

    def test_windows_filters(self):
        csv_text = ("time,event_id,user,ip,logon_type\n"
                    "2026-11-20T08:00:00Z,4624,svc,10.0.0.5,5\n"   # service logon, skipped
                    "2026-11-20T08:00:01Z,4624,u,10.0.0.5,3\n"
                    "2026-11-20T08:00:02Z,4625,u,-,3\n"            # no address, skipped
                    "2026-11-20T08:00:03Z,4625,u,10.0.0.6,3\n")
        ev = list(lt.parse_win_csv(io.StringIO(csv_text)))
        self.assertEqual([(e.kind, e.ip) for e in ev], [("ok", "10.0.0.5"), ("fail", "10.0.0.6")])

    def test_windows_missing_columns_exits(self):
        with self.assertRaises(SystemExit):
            list(lt.parse_win_csv(io.StringIO("a,b\n1,2\n")))


class TestAnalysis(unittest.TestCase):
    def setUp(self):
        with open(AUTH, encoding="utf-8") as fh:
            ev = list(lt.parse_auth_log(fh, 2026))
        with open(WIN, newline="", encoding="utf-8") as fh:
            ev += list(lt.parse_win_csv(fh))
        self.findings, self.summary = lt.analyse(ev)

    def test_burst_detected(self):
        self.assertIn(("BRUTE-FORCE", "203.0.113.50"), rules(self.findings))
        self.assertIn(("BRUTE-FORCE", "203.0.113.77"), rules(self.findings))

    def test_slow_spray_is_not_a_burst_but_is_a_spray(self):
        r = rules(self.findings, "198.51.100.7")
        self.assertIn(("SPRAY", "198.51.100.7"), r)
        self.assertNotIn(("BRUTE-FORCE", "198.51.100.7"), r)

    def test_fail_then_success(self):
        self.assertIn(("FAIL-THEN-SUCCESS", "203.0.113.50"), rules(self.findings))

    def test_internal_typo_is_quiet(self):
        self.assertEqual(rules(self.findings, "10.10.30.20"), set())

    def test_external_success_without_failures_is_medium_only(self):
        r = [f for f in self.findings if f["ip"] == "198.51.100.99"]
        self.assertEqual([(f["rule"], f["severity"]) for f in r], [("EXTERNAL-LOGIN", "medium")])

    def test_documentation_ranges_count_as_external(self):
        self.assertFalse(lt.is_internal("203.0.113.5"))
        self.assertTrue(lt.is_internal("10.10.20.10"))
        self.assertTrue(lt.is_internal("::1"))
        self.assertFalse(lt.is_internal("not-an-ip"))

    def test_exit_code_reflects_high(self):
        self.assertEqual(lt.main(["--auth-log", AUTH, "--year", "2026"]), 1)

    def test_clean_input_exit_zero(self):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".log", delete=False) as t:
            t.write("2026-11-20T09:01:11+00:00 h sshd[1]: Accepted publickey for u from 10.10.30.20 port 1 ssh2\n")
        try:
            self.assertEqual(lt.main(["--auth-log", t.name]), 0)
        finally:
            os.unlink(t.name)


if __name__ == "__main__":
    unittest.main()
