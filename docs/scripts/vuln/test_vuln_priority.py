import gzip, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
import vuln_priority as m

H = os.path.dirname(__file__)
S = lambda n: os.path.join(H, "samples", n)

def f(cve, cvss, crit="medium", exp="internal", asset="a"):
    return dict(cve=cve, asset=asset, cvss=str(cvss), criticality=crit, exposure=exp)

class T(unittest.TestCase):
    def test_kev_forces_p1_even_with_low_cvss(self):
        r, _ = m.run([f("CVE-2099-0001", 3.0)], {}, {"CVE-2099-0001"})
        self.assertEqual(r[0]["priority"], "P1")
    def test_high_epss_p1(self):
        r, _ = m.run([f("CVE-2099-0001", 5.0)], {"CVE-2099-0001": (0.6, 0.99)}, set())
        self.assertEqual(r[0]["priority"], "P1")
    def test_mid_epss_needs_context_for_p2(self):
        e = {"CVE-2099-0001": (0.2, 0.9)}
        self.assertEqual(m.run([f("CVE-2099-0001", 5.0, "high")], e, set())[0][0]["priority"], "P2")
        self.assertEqual(m.run([f("CVE-2099-0001", 5.0, "low", "internet")], e, set())[0][0]["priority"], "P2")
        self.assertEqual(m.run([f("CVE-2099-0001", 5.0, "low")], e, set())[0][0]["priority"], "P3")
    def test_cvss_only_tiers(self):
        self.assertEqual(m.run([f("CVE-2099-0001", 9.8, "low", "internet")], {}, set())[0][0]["priority"], "P2")
        self.assertEqual(m.run([f("CVE-2099-0001", 9.8)], {}, set())[0][0]["priority"], "P3")
        self.assertEqual(m.run([f("CVE-2099-0001", 4.0)], {}, set())[0][0]["priority"], "P4")
    def test_missing_epss_is_unscored_not_zero(self):
        r, _ = m.run([f("CVE-2099-0001", 8.0)], {"CVE-2099-0009": (0.0, 0.0)}, set())
        self.assertIn("no EPSS score", r[0]["why"]); self.assertIsNone(r[0]["epss"])
    def test_bad_rows_reported_not_fatal(self):
        r, bad = m.run([f("not-a-cve", 5), f("CVE-2099-0002", "x"), f("CVE-2099-0003", 5)], {}, set())
        self.assertEqual(len(r), 1); self.assertEqual(len(bad), 2)
    def test_cvss_rank_differs_from_priority(self):
        r, _ = m.run([f("CVE-2099-0001", 9.8), f("CVE-2099-0002", 6.0)], {"CVE-2099-0002": (0.9, 0.99)}, set())
        self.assertEqual(r[0]["cve"], "CVE-2099-0002"); self.assertEqual(r[0]["cvss_rank"], 2)
    def test_read_epss_skips_comment_and_gzip(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "e.csv.gz")
            with gzip.open(p, "wt") as fh: fh.write("#model_version:x,score_date:y\ncve,epss,percentile\nCVE-2099-0005,0.3,0.8\n")
            self.assertEqual(m.read_epss(p), {"CVE-2099-0005": (0.3, 0.8)})
    def test_read_kev_json_and_csv(self):
        self.assertEqual(m.read_kev(S("kev.sample.json")), {"CVE-2099-0007"})
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "k.csv")
            with open(p, "w") as fh: fh.write("cveID,vendorProject\nCVE-2099-0008,X\n")
            self.assertEqual(m.read_kev(p), {"CVE-2099-0008"})
    def test_sample_end_to_end(self):
        self.assertEqual(m.main([S("findings.sample.csv"), "--epss", S("epss.sample.csv"), "--kev", S("kev.sample.json")]), 1)
        self.assertEqual(m.main([S("findings.sample.csv")]), 0)   # no EPSS/KEV: no P1 possible
        self.assertEqual(m.main(["/none"]), 2)

if __name__ == "__main__":
    unittest.main()
