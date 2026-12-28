import os, sys, unittest
sys.path.insert(0, os.path.dirname(__file__))
import typosquat as t

def w(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)

P = ["termlesslab.com"]
class T(unittest.TestCase):
    def test_split(self):
        self.assertEqual(t.split("www.Example.co.uk"), ("example", "co.uk"))
        self.assertEqual(t.split("mail.example.com"), ("example", "com"))
    def test_distance(self):
        self.assertEqual(t.distance("abc", "acb"), 1)
        self.assertEqual(t.distance("kitten", "sitting"), 3)
    def test_tld_swap(self):
        self.assertTrue(any("different top-level" in r for r in t.check("termlesslab.net", P)))
    def test_one_slip(self):
        self.assertTrue(any("edit" in r for r in t.check("termlesslb.com", P)))
    def test_homoglyph_digit(self):
        self.assertTrue(any("look-alike" in r for r in t.check("termless1ab.com", P)))
    def test_rn_for_m(self):
        self.assertTrue(any("look-alike" in r for r in t.check("terrnlesslab.com", P)))
    def test_cyrillic(self):
        self.assertTrue(t.check("termlеsslab.com", P))  # Cyrillic e
    def test_embedded(self):
        self.assertTrue(any("inside" in r for r in t.check("termlesslab-login.com", P)))
    def test_exact_match_clean(self):
        self.assertEqual(t.check("termlesslab.com", P), [])
        self.assertEqual(t.check("www.termlesslab.com", P), [])
    def test_unrelated_clean(self):
        self.assertEqual(t.check("example.org", P), [])
    def test_punycode_flagged(self):
        self.assertTrue(any("internationalised" in r for r in t.check("xn--80ak6aa92e.com", P)))
    def test_generate(self):
        g = t.generate("termlesslab.com")
        self.assertIn("termlesslb.com", g); self.assertIn("termlesslab.net", g)
        self.assertNotIn("termlesslab.com", g)
    def test_cli_exit(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            a, b = os.path.join(d, "a"), os.path.join(d, "b")
            w(a, "termlesslab.com\n"); w(b, "example.org\ntermlesslab.net\n")
            self.assertEqual(t.main(["check", "--protected", a, "--observed", b]), 1)
            w(b, "example.org\n")
            self.assertEqual(t.main(["check", "--protected", a, "--observed", b]), 0)

if __name__ == "__main__":
    unittest.main()
