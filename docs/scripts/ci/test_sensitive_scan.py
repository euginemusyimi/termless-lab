import os
import tempfile
import unittest

import sensitive_scan as ss

# Dangerous-looking strings are assembled at run time so this file does not
# trip the scanner it tests.
PEM = "-----BEGIN " + "PRIVATE KEY-----"
AWS = "AK" + "IA" + "ABCDEFGHIJKLMNOP"
PUBLIC_IP = ".".join(["93", "184", "216", "34"])
MAC = ":".join(["aa", "bb", "cc", "dd", "ee", "ff"])
MAIL = "someone" + "@" + "corp-domain.test"


def make_tree(files):
    root = tempfile.mkdtemp()
    for rel, body in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(body)
    return root


def whats(findings):
    return [f[3] for f in findings]


class TestScan(unittest.TestCase):
    def test_forbidden_filenames(self):
        root = make_tree({"a/lab.ovpn": "x", "config.xml": "x", "opnsense-config-20261129T0000Z-ab.xml": "x", "terraform.tfstate": "{}",
                          "dev.tfvars": "x", ".env": "x", "docs/ok.md": "fine"})
        found = ss.scan_tree(root)
        self.assertEqual(sum(1 for f in found if f[0] == "high" and f[3].startswith("forbidden")), 6)

    def test_content_high(self):
        root = make_tree({"n.md": f"{PEM}\nkey {AWS}\napi_key = \"abcd1234efgh5678\"\n"})
        w = whats(ss.scan_tree(root))
        self.assertIn("private key block", w)
        self.assertIn("AWS access key id", w)
        self.assertIn("secret assignment", w)

    def test_medium_content(self):
        root = make_tree({"n.md": f"server {PUBLIC_IP}\nmac {MAC}\nmail {MAIL}\n"})
        w = " | ".join(whats(ss.scan_tree(root)))
        self.assertIn("public IPv4", w)
        self.assertIn("MAC address", w)
        self.assertIn("e-mail address", w)

    def test_things_that_must_stay_quiet(self):
        quiet = "\n".join([
            "lan 10.10.20.1 and 192.168.1.1 and 172.20.0.5",
            "doc ranges 203.0.113.9 198.51.100.4 192.0.2.7",
            "mask 255.255.255.0 wildcard 0.0.0.255",
            "resolver 8.8.8.8",
            "version 1.2.3.400 and 999.1.1.1",
            "password: REDACTED",
            "token: ${TOKEN}",
            "secret = <your secret here>",
            "$InitialPassword = Read-Host -Prompt 'x' -AsSecureString",
            "Endpoint protection, device management and passwords: plans/page.md",
            "mail noreply@example.com",
            "token = base64.b64encode(raw).decode()",
            "key, secret = read_credentials(path)",
        ])
        root = make_tree({"n.md": quiet})
        self.assertEqual(ss.scan_tree(root), [])

    def test_inline_ignore(self):
        root = make_tree({"n.md": f"{PUBLIC_IP} scan:ignore\n"})
        self.assertEqual(ss.scan_tree(root), [])

    def test_framing_only_in_markdown(self):
        root = make_tree({"n.md": "my resume says\n", "s.py": "# resume\n", "users.csv": "a,Recruiter\n"})
        found = ss.scan_tree(root)
        self.assertEqual([f[1] for f in found], ["n.md"])
        self.assertEqual(ss.scan_tree(root, framing=False), [])

    def test_skip_dirs_and_binary(self):
        root = make_tree({".git/x.md": f"{PEM}\n", "site/x.md": f"{PEM}\n"})
        with open(os.path.join(root, "pic.png"), "wb") as fh:
            fh.write(b"\x89PNG\xff\xfe")
        self.assertEqual(ss.scan_tree(root), [])

    def test_exit_codes(self):
        dirty = make_tree({"n.md": f"{PUBLIC_IP}\n"})
        self.assertEqual(ss.main([dirty]), 1)
        self.assertEqual(ss.main([dirty, "--fail-on", "high"]), 0)
        clean = make_tree({"n.md": "all good\n"})
        self.assertEqual(ss.main([clean]), 0)


if __name__ == "__main__":
    unittest.main()
