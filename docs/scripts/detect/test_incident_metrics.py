import os, statistics, sys, unittest
sys.path.insert(0, os.path.dirname(__file__))
import incident_metrics as m

def load():
    import csv
    p = os.path.join(os.path.dirname(__file__), "samples", "incidents.sample.csv")
    with open(p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))

class T(unittest.TestCase):
    def test_values(self):
        s, _ = m.analyse(load())
        self.assertEqual(s["high"]["detect"], [90.0])
        self.assertEqual(s["high"]["contain"], [45.0])
        self.assertEqual(sorted(s["medium"]["contain"]), [30.0, 40.0])
        self.assertEqual(statistics.median(s["all"]["resolve"]), 780.0)  # median of 1440 and 120 minutes
    def test_missing_occurred_excluded_and_noted(self):
        s, p = m.analyse(load())
        self.assertEqual(len(s["medium"]["detect"]), 1)
        self.assertTrue(any("no 'occurred'" in x for x in p))
    def test_open_incident_noted(self):
        _, p = m.analyse(load())
        self.assertTrue(any("no resolved time" in x for x in p))
    def test_negative_flagged_not_counted(self):
        s, p = m.analyse(load())
        self.assertEqual(s["low"]["detect"] if "low" in s else [], [])
        self.assertTrue(any("INC-004" in x and "negative" in x for x in p))
    def test_bad_time(self):
        _, p = m.analyse([dict(id="X", severity="high", occurred="yesterday", detected="", contained="", resolved="")])
        self.assertTrue(any("could not be read" in x for x in p))
    def test_fmt(self):
        self.assertEqual(m.fmt(45), "45 min"); self.assertEqual(m.fmt(180), "3.0 h"); self.assertEqual(m.fmt(2880), "2.0 d")
    def test_cli(self):
        self.assertEqual(m.main([os.path.join(os.path.dirname(__file__), "samples", "incidents.sample.csv")]), 0)
        self.assertEqual(m.main(["/nonexistent.csv"]), 2)

if __name__ == "__main__":
    unittest.main()
