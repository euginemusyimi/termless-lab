import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
import sbom_check as m

S = lambda n: os.path.join(os.path.dirname(__file__), "samples", n)

class T(unittest.TestCase):
    def test_cdx_audit(self):
        fmt, doc = m.load(S("app.cdx.sample.json"))
        sb, cov, n = m.audit(fmt, doc)
        self.assertEqual(n, 3)
        self.assertFalse(sb["SBOM Author Signature"]); self.assertTrue(sb["SBOM Generation Context"])
        self.assertEqual(cov["Component Name"], 3); self.assertEqual(cov["Component Version"], 2)
        self.assertEqual(cov["Component Dependency Relationship"], 2)
    def test_spdx_audit_marks_uncheckable(self):
        fmt, doc = m.load(S("app.spdx.sample.json"))
        sb, cov, n = m.audit(fmt, doc)
        self.assertIsNone(sb["SBOM Version"]); self.assertTrue(sb["SBOM Tool Version"])
        self.assertEqual(cov["Component License"], 1)   # NOASSERTION does not count
    def test_find(self):
        fmt, doc = m.load(S("app.cdx.sample.json"))
        self.assertEqual([c["name"] for c in m.find(m.components(fmt, doc), "OLD")], ["olddep"])
    def test_affected_exact_version_only(self):
        fmt, doc = m.load(S("app.cdx.sample.json"))
        import csv
        with open(S("affected.sample.csv"), newline="") as fh:
            hits = m.affected(m.components(fmt, doc), list(csv.DictReader(fh)))
        self.assertEqual([(h["component"], h["cve"]) for h in hits], [("olddep", "CVE-2099-1111")])
    def test_purl_name(self):
        self.assertEqual(m.purl_name("pkg:npm/%40scope/pkg@1.0"), "@scope/pkg")
        self.assertEqual(m.purl_name(""), "")
    def test_rejects_other_json(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.json")
            with open(p, "w") as fh: json.dump({"a": 1}, fh)
            with self.assertRaises(ValueError): m.load(p)
            with open(p, "w") as fh: fh.write("[1]")
            with self.assertRaises(ValueError): m.load(p)
    def test_tools_legacy_list_form(self):
        doc = {"bomFormat": "CycloneDX", "specVersion": "1.4", "metadata": {"tools": [{"name": "x", "version": "1"}]}}
        self.assertTrue(m.sbom_level("CycloneDX", doc)["SBOM Tool Version"])
    def test_cli_exit_codes(self):
        self.assertEqual(m.main(["audit", S("app.cdx.sample.json")]), 1)       # signature missing
        self.assertEqual(m.main(["find", S("app.cdx.sample.json"), "lib"]), 0)
        self.assertEqual(m.main(["affected", S("app.cdx.sample.json"), S("affected.sample.csv")]), 1)
        self.assertEqual(m.main(["audit", "/none.json"]), 2)

if __name__ == "__main__":
    unittest.main()
