import os, unittest
from datetime import date
from intune_report import analyse, build_of, main
import csv

HERE = os.path.dirname(__file__)
SAMPLE = os.path.join(HERE, "samples", "intune-devices.sample.csv")
TODAY = date(2026, 12, 23)

def rows(): return list(csv.DictReader(open(SAMPLE, newline="")))

class IntuneTests(unittest.TestCase):
    def test_flags(self):
        r = dict(analyse(rows(), TODAY, 14, 26000))
        self.assertEqual(r["LAB-WIN11-01"], [])
        self.assertEqual(r["LAB-WIN11-02"], ["NONCOMPLIANT"])
        self.assertEqual(r["LAB-WIN11-03"], ["STALE"])
        self.assertEqual(r["LAB-WIN11-04"], ["UNENCRYPTED", "OLD_OS"])
        self.assertEqual(r["LAB-WIN11-05"], ["NO_OWNER"])
    def test_no_min_build_no_old_os(self):
        self.assertNotIn("OLD_OS", dict(analyse(rows(), TODAY))["LAB-WIN11-04"])
    def test_stale_boundary(self):
        r = [{"DeviceName": "a", "ComplianceState": "Compliant", "LastCheckIn": "2026-12-09", "OSVersion": "10.0.1.1", "IsEncrypted": "Yes", "PrimaryUser": "u"}]
        self.assertEqual(analyse(r, TODAY, 14)[0][1], [])          # exactly 14 days
        self.assertEqual(analyse(r, TODAY, 13)[0][1], ["STALE"])
    def test_bad_date_is_stale(self):
        r = [{"DeviceName": "a", "ComplianceState": "Compliant", "LastCheckIn": "n/a", "OSVersion": "x", "IsEncrypted": "Yes", "PrimaryUser": "u"}]
        self.assertIn("STALE", analyse(r, TODAY)[0][1])
    def test_build_of(self): self.assertEqual(build_of("10.0.26100.2605"), 26100); self.assertIsNone(build_of("x"))
    def test_exit_codes(self):
        self.assertEqual(main([SAMPLE, "--today", "2026-12-23"]), 2)
        self.assertEqual(main(["/nonexistent.csv"]), 1)
    def test_custom_column(self):
        r = [{"Name": "a", "Compliance": "Compliant", "LastCheckIn": "2026-12-22", "OSVersion": "10.0.1.1", "IsEncrypted": "Yes", "PrimaryUser": "u"}]
        self.assertEqual(analyse(r, TODAY, cols={"name": "Name", "compliance": "Compliance"})[0], ("a", []))

if __name__ == "__main__": unittest.main()
