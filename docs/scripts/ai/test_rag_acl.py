import unittest
from rag_acl import Store, cosine

def build():
    s = Store()
    s.add("Q3 acquisition target list (fictional)", [1.0, 0.0], "acme", ["exec"])
    s.add("Public holiday schedule", [0.2, 0.9], "acme", ["all-staff", "exec"])
    s.add("Other tenant's price list", [1.0, 0.0], "globex", ["all-staff"])
    return s

JUNIOR = {"tenant": "acme", "groups": ["all-staff"]}
EXEC = {"tenant": "acme", "groups": ["exec", "all-staff"]}

class AclTests(unittest.TestCase):
    def test_exact_match_chunk_never_returned_to_junior(self):
        r = build().search(JUNIOR, [1.0, 0.0])          # similarity to the M&A chunk would be 1.0
        self.assertEqual([t for _, t in r], ["Public holiday schedule"])
    def test_exec_sees_it_first(self):
        self.assertEqual(build().search(EXEC, [1.0, 0.0])[0][1], "Q3 acquisition target list (fictional)")
    def test_cross_tenant_blocked_even_with_group_match(self):
        r = build().search({"tenant": "acme", "groups": ["all-staff"]}, [1.0, 0.0])
        self.assertNotIn("Other tenant's price list", [t for _, t in r])
    def test_no_group_no_results(self):
        self.assertEqual(build().search({"tenant": "acme", "groups": []}, [1.0, 0.0]), [])
    def test_result_count_does_not_reveal_hidden(self):
        s = build(); n1 = len(s.search(JUNIOR, [1.0, 0.0], k=5)); s.add("secret", [1, 0], "acme", ["exec"])
        self.assertEqual(n1, len(s.search(JUNIOR, [1.0, 0.0], k=5)))
    def test_cosine(self):
        self.assertAlmostEqual(cosine([1, 0], [1, 0]), 1.0); self.assertEqual(cosine([0, 0], [1, 0]), 0.0)

if __name__ == "__main__": unittest.main()
