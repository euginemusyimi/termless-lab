import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
import drift_check as m

NM = """<nmaprun>{}</nmaprun>"""
def host(ip, ports):
    p = "".join(f'<port protocol="tcp" portid="{n}"><state state="{s}"/></port>' for n, s in ports)
    return f'<host><address addr="{ip}" addrtype="ipv4"/><ports>{p}</ports></host>'

def w(path, text):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)

class T(unittest.TestCase):
    def test_devices(self):
        inv = [dict(mac="AA:BB:CC:00:00:01", name="dc01", ip="10.10.20.10")]  # scan:ignore (made-up MAC)
        seen = [dict(mac="aa-bb-cc-00-00-01", ip="10.10.20.11"), dict(mac="de:ad:be:ef:00:01", ip="10.10.20.50", hostname="x"),  # scan:ignore (made-up MAC)
                dict(mac="de:ad:be:ef:00:02", ip="10.10.20.50")]  # scan:ignore (made-up MAC)
        r = {x[1] for x in m.devices(inv, seen)}
        self.assertEqual(r, {"ADDRESS-CHANGED", "UNKNOWN-DEVICE", "DUPLICATE-IP"})
    def test_devices_clean(self):
        inv = [dict(mac="aa:bb:cc:00:00:01", name="a", ip="10.0.0.1")]  # scan:ignore (made-up MAC)
        self.assertEqual(m.devices(inv, [dict(mac="AA:BB:CC:00:00:01", ip="10.0.0.1")]), [])  # scan:ignore (made-up MAC)
    def test_ports(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = os.path.join(d, "a.xml"), os.path.join(d, "b.xml")
            w(a, NM.format(host("10.0.0.1", [(22, "open"), (80, "open")]) + host("10.0.0.9", [(22, "open")])))
            w(b, NM.format(host("10.0.0.1", [(22, "open"), (3389, "open"), (80, "closed")]) + host("10.0.0.7", [])))
            f = {(x[1]) for x in m.ports(m.read_nmap(a), m.read_nmap(b))}
        self.assertEqual(f, {"NEW-OPEN-PORT", "PORT-CLOSED", "NEW-HOST", "HOST-MISSING"})
    def test_xml_entities_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.xml")
            w(p, '<!DOCTYPE a [<!ENTITY e "x">]><nmaprun/>')
            with self.assertRaises(ValueError): m.read_nmap(p)
    def test_files_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            root = os.path.join(d, "root"); os.mkdir(root)
            w(os.path.join(root, "a.txt"), "one"); w(os.path.join(root, "b.txt"), "two")
            man = os.path.join(d, "m.json")
            self.assertEqual(m.main(["files", "create", "--root", root, "--manifest", man]), 0)
            self.assertEqual(m.main(["files", "verify", "--root", root, "--manifest", man]), 0)
            w(os.path.join(root, "a.txt"), "changed"); w(os.path.join(root, "c.txt"), "new"); os.remove(os.path.join(root, "b.txt"))
            import json
            with open(man) as fh:
                f = {x[1] for x in m.verify(json.load(fh), m.hash_tree(root))}
            self.assertEqual(f, {"FILE-MODIFIED", "FILE-NEW", "FILE-MISSING"})
            self.assertEqual(m.main(["files", "verify", "--root", root, "--manifest", man]), 1)
    def test_exclude(self):
        with tempfile.TemporaryDirectory() as d:
            w(os.path.join(d, "keep"), "x"); w(os.path.join(d, "skip"), "y")
            self.assertEqual(list(m.hash_tree(d, {"skip"})), ["keep"])
    def test_missing_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(m.main(["files", "verify", "--root", d, "--manifest", os.path.join(d, "none.json")]), 2)

if __name__ == "__main__":
    unittest.main()
