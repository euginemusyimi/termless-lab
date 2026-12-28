import io
import os
import unittest
from contextlib import redirect_stdout
from datetime import date

import access_recert as ar
import config_review as cr

S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "samples")


def kinds(fs):
    return {(f["finding"], f["username"]) for f in fs}


class AccessTests(unittest.TestCase):
    def run_review(self, **kw):
        return ar.review(ar.read_csv(S + "/hr.csv"), ar.read_csv(S + "/accounts.csv"), ar.read_csv(S + "/roles.csv"),
                         privileged={"Domain Admins"}, as_of=date(2026, 11, 26), **kw)

    def test_expected_findings(self):
        k = kinds(self.run_review())
        self.assertIn(("LEAVER-ENABLED", "carol.demo"), k)
        self.assertIn(("LEAVER-GROUPS", "carol.demo"), k)
        self.assertIn(("ORPHAN", "svc.legacy"), k)
        self.assertIn(("EXCESS-ACCESS", "dave.demo"), k)
        self.assertIn(("STALE", "erin.demo"), k)
        self.assertIn(("PRIVILEGED", "bob.demo"), k)
        self.assertIn(("NO-ACCOUNT", "frank.demo"), k)

    def test_clean_accounts_not_flagged(self):
        k = kinds(self.run_review())
        self.assertFalse([x for x in k if x[1] == "alice.demo"])

    def test_privileged_group_not_reported_as_excess(self):
        k = kinds(self.run_review())
        self.assertNotIn(("EXCESS-ACCESS", "bob.demo"), k)

    def test_exit_code_and_output(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = ar.main(["--hr", S + "/hr.csv", "--accounts", S + "/accounts.csv", "--roles", S + "/roles.csv",
                            "--privileged", "Domain Admins", "--as-of", "2026-11-26"])
        self.assertEqual(code, 1)
        self.assertIn("LEAVER-ENABLED", buf.getvalue())


class ConfigTests(unittest.TestCase):
    def test_bad_iam(self):
        msgs = " | ".join(f[3] for f in cr.review_file(S + "/iam-policy-bad.json"))
        self.assertIn('Allow Action "*"', msgs)
        self.assertIn("service-wide wildcard action s3:*", msgs)
        self.assertIn("PassRole", msgs)

    def test_ok_iam_clean(self):
        self.assertEqual(cr.review_file(S + "/iam-policy-ok.json"), [])

    def test_public_bucket(self):
        fs = cr.review_file(S + "/s3-bucket-policy-public.json")
        self.assertTrue(any("public access" in f[3] for f in fs))

    def test_sg(self):
        fs = cr.review_file(S + "/sg-bad.json")
        msgs = [f[3] for f in fs]
        self.assertEqual(sum("SSH" in m for m in msgs), 1)
        self.assertFalse(any("443" in m for m in msgs))       # HTTPS from anywhere is not flagged
        self.assertFalse(any("all traffic" in m for m in msgs))  # 203.0.113.0/24 is not "anywhere"

    def test_nsg(self):
        fs = cr.review_file(S + "/nsg-rules-bad.json")
        ids = {(f[2], f[3]) for f in fs}
        self.assertIn(("Allow-RDP-Any", "RDP (3389) open to the internet"), ids)
        self.assertIn(("Allow-All-Internet", "all ports allowed from anywhere"), ids)
        self.assertFalse([i for i in ids if i[0] in ("Allow-SSH-MyIP", "Allow-Web")])


if __name__ == "__main__":
    unittest.main()
