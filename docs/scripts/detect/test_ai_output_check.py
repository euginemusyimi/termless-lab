import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
import ai_output_check as m

EV = "Jan 5 sshd: Failed password for root from 203.0.113.9 port 22\nAlso seen: bad.example.com and CVE-2099-0001"

class T(unittest.TestCase):
    def test_supported(self):
        self.assertEqual(m.grounding(EV, "Attacker 203.0.113.9 used bad[.]example[.]com (CVE-2099-0001)."), [])
    def test_invented_ip_and_cve(self):
        un = m.grounding(EV, "Attacker 203.0.113.9 also used 198.51.100.77 and CVE-2099-9999.")
        self.assertEqual(sorted(un), ["198.51.100.77", "cve-2099-9999"])
    def test_invented_hash_and_domain(self):
        un = m.grounding(EV, "Hash " + "a" * 64 + " from evil.example.net")
        self.assertIn("a" * 64, un); self.assertIn("evil.example.net", un)
    def test_prose_without_indicators_passes(self):
        self.assertEqual(m.grounding(EV, "Looks like a brute-force attempt."), [])
    def test_exposure(self):
        txt = "analyse this\npassword = hunter2hunter2\n-----BEGIN RSA PRIVATE KEY-----\ncontact bob@example.org"  # scan:ignore (fictional test value)
        labels = {l for _, l in m.exposure(txt)}
        self.assertEqual(labels, {"password assignment", "private key block", "e-mail address"})
    def test_exposure_placeholder_ignored(self):
        self.assertEqual(m.exposure("password = <redacted>\npassword: ****"), [])
    def test_exposure_clean(self):
        self.assertEqual(m.exposure("Failed password for root from 203.0.113.9"), [])
    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            def w(n, t):
                p = os.path.join(d, n)
                with open(p, "w", encoding="utf-8") as fh: fh.write(t)
                return p
            ev = w("e", EV)
            self.assertEqual(m.main(["--evidence", ev, "--summary", w("s1", "from 203.0.113.9")]), 0)
            self.assertEqual(m.main(["--evidence", ev, "--summary", w("s2", "from 198.51.100.77")]), 1)
            self.assertEqual(m.main(["--evidence", ev, "--summary", w("s3", "ok"), "--prompt", w("p", "api_key = " + "k" * 30)]), 1)
        self.assertEqual(m.main(["--evidence", "/none", "--summary", "/none"]), 2)

if __name__ == "__main__":
    unittest.main()
