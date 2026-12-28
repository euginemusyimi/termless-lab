import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
import crosslink_check as m

def make(d, files):
    os.makedirs(os.path.join(d, "plans"))
    for n, t in files.items():
        with open(os.path.join(d, "plans", n), "w", encoding="utf-8") as fh:
            fh.write(t)

class T(unittest.TestCase):
    def test_links_counted_with_anchors(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, {"a.md": "see [b](b.md#x)", "b.md": "see [a](a.md)"})
            pages, out, inn = m.analyse(os.path.join(d, "plans"))
            self.assertEqual(out["a.md"], {"b.md"}); self.assertEqual(inn["a.md"], {"b.md"})
            self.assertEqual(m.main([d]), 0)
    def test_orphan_detected(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, {"a.md": "[b](b.md)", "b.md": "x", "c.md": "[b](b.md)"})
            self.assertEqual(m.main([d]), 1)   # a and c have no inbound
    def test_self_link_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, {"a.md": "[me](a.md)"})
            self.assertEqual(m.main([d]), 1)
    def test_missing_dir(self):
        self.assertEqual(m.main(["/nonexistent"]), 2)

if __name__ == "__main__":
    unittest.main()
