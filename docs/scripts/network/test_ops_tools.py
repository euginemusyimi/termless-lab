import os
import tempfile
import unittest
from datetime import date

import lifecycle_check as lc
import net_report as nr

HERE = os.path.dirname(__file__)
SAMPLE = os.path.join(HERE, "samples", "interface-samples.sample.csv")
LIFE = os.path.join(HERE, "samples", "lifecycle.sample.csv")


def tmp(text):
    f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
    f.write(text)
    f.close()
    return f.name


class TestReport(unittest.TestCase):
    def test_p95_nearest_rank(self):
        self.assertEqual(nr.p95(list(range(1, 21))), 19)   # ceil(0.95*20)=19th value
        self.assertEqual(nr.p95([7]), 7)

    def test_sample_flags(self):
        rows, bad = nr.load(SAMPLE)
        self.assertEqual((len(rows), bad), (12, 0))
        items = {(i["device"]): i for i in nr.summarise(rows, 70, 99.5)}
        self.assertEqual(items["core-sw-example"]["flags"], [])
        self.assertTrue(any("utilisation" in f for f in items["edge-fw-example"]["flags"]))
        self.assertAlmostEqual(items["branch-rtr-example"]["avail"], 50.0)
        self.assertTrue(any("availability" in f for f in items["branch-rtr-example"]["flags"]))

    def test_utilisation_uses_busier_direction(self):
        p = tmp("timestamp,device,interface,in_bps,out_bps,link_bps,up\nt,d,i,10,500,1000,1\n")
        rows, _ = nr.load(p)
        self.assertAlmostEqual(rows[0]["util"], 50.0)

    def test_bad_rows_counted_and_missing_columns_rejected(self):
        p = tmp("timestamp,device,interface,in_bps,out_bps,link_bps,up\nt,d,i,1,1,0,1\nt,d,i,x,1,10,1\nt,d,i,1,1,10,2\nt,d,i,1,1,10,1\n")
        rows, bad = nr.load(p)
        self.assertEqual((len(rows), bad), (1, 3))
        with self.assertRaises(ValueError):
            nr.load(tmp("a,b\n1,2\n"))

    def test_main_exit_codes(self):
        self.assertEqual(nr.main([SAMPLE]), 2)
        ok = tmp("timestamp,device,interface,in_bps,out_bps,link_bps,up\nt,d,i,1,1,100,1\n")
        self.assertEqual(nr.main([ok]), 0)
        self.assertEqual(nr.main([tmp("a,b\n")]), 1)


class TestLifecycle(unittest.TestCase):
    TODAY = date(2026, 12, 20)

    def status(self, row):
        base = {"item": "x", "kind": "k", "end_of_sale": "", "end_of_support": "", "notes": ""}
        base.update(row)
        return lc.classify(base, self.TODAY, 180)[0]

    def test_states(self):
        self.assertEqual(self.status({"end_of_support": "2026-06-30"}), "EXPIRED")
        self.assertEqual(self.status({"end_of_support": "2027-01-16"}), "SOON")
        self.assertEqual(self.status({"end_of_sale": "2025-01-01", "end_of_support": "2029-01-01"}), "NOSALE")
        self.assertEqual(self.status({}), "UNKNOWN")
        self.assertEqual(self.status({"end_of_sale": "2030-01-01", "end_of_support": "2032-01-01"}), "OK")

    def test_boundary_inclusive(self):
        self.assertEqual(self.status({"end_of_support": "2027-06-18"}), "SOON")   # exactly 180 days
        self.assertEqual(self.status({"end_of_support": "2027-06-19"}), "OK")

    def test_sample_sorted_worst_first(self):
        res = lc.run(LIFE, self.TODAY, 180)
        self.assertEqual([r[0] for r in res], ["EXPIRED", "SOON", "NOSALE", "NOSALE", "UNKNOWN"])

    def test_bad_date_and_exit(self):
        with self.assertRaises(ValueError):
            lc.run(tmp("item,kind,end_of_sale,end_of_support,notes\na,b,,31/12/2026,\n"), self.TODAY, 180)
        self.assertEqual(lc.main([LIFE, "--today", "2026-12-20"]), 2)
        fine = tmp("item,kind,end_of_sale,end_of_support,notes\na,b,,2035-01-01,\n")
        self.assertEqual(lc.main([fine, "--today", "2026-12-20"]), 0)


if __name__ == "__main__":
    unittest.main()
