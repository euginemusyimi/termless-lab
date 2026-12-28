import os, sys, tempfile, unittest, base64
sys.path.insert(0, os.path.dirname(__file__))
import ioc_tool as m

class T(unittest.TestCase):
    def test_refang(self):
        self.assertEqual(m.refang("hxxps://evil[.]example[.]com/a"), "https://evil.example.com/a")
        self.assertEqual(m.refang("bob[at]example(.)org"), "bob@example.org")
    def test_defang_url_and_ip(self):
        d = m.defang("see http://bad.example.com/x and 203.0.113.5")
        self.assertIn("hxxp://bad[.]example[.]com/x", d)
        self.assertIn("203[.]0[.]113[.]5", d)
    def test_extract_basic(self):
        r = m.extract("Visit hxxp://short.example.net/a?b=1 from 198.51.100.7, mail bob@example.org, CVE-2024-12345 "
                      "md5 d41d8cd98f00b204e9800998ecf8427e")
        self.assertIn("http://short.example.net/a?b=1", r["urls"])
        self.assertIn("198.51.100.7", r["ips"])
        self.assertIn("example.org", r["domains"])
        self.assertIn("short.example.net", r["domains"])
        self.assertEqual(r["cves"], ["CVE-2024-12345"])
        self.assertEqual(r["hashes"]["md5"], ["d41d8cd98f00b204e9800998ecf8427e"])
    def test_invalid_ip_skipped(self):
        self.assertEqual(m.extract("999.1.1.1 and 10.0.0.300")["ips"], [])
    def test_filenames_not_domains(self):
        self.assertEqual(m.extract("open report.txt and notes.docx")["domains"], [])
    def test_shortener_flagged(self):
        self.assertEqual(m.extract("http://bit.ly/abc123")["shorteners"], ["bit.ly"])
    def test_sha256_not_also_md5(self):
        h = "a" * 64
        r = m.extract(h)
        self.assertEqual(r["hashes"]["sha256"], [h]); self.assertEqual(r["hashes"]["md5"], [])
    def test_file_hashes(self):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(b"abc")
        try:
            h = m.file_hashes(f.name)
        finally:
            os.unlink(f.name)
        self.assertEqual(h["md5"], "900150983cd24fb0d6963f7d28e17f72")
        self.assertEqual(h["sha256"], "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
    def test_decode_ps(self):
        enc = base64.b64encode("Write-Host hi".encode("utf-16-le")).decode()
        self.assertEqual(m.decode_ps(enc), "Write-Host hi")
    def test_decode_ps_bad(self):
        with self.assertRaises(ValueError): m.decode_ps("!!!notbase64")
    def test_cli_hash_missing_file(self):
        self.assertEqual(m.main(["hash", "/nonexistent/file"]), 2)

if __name__ == "__main__":
    unittest.main()
