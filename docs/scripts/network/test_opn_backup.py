import base64
import os
import stat
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import opn_backup as ob

KEY, SEC = "fakekey-abc123", "fakeval-xyz789"
CONFIG = (b'<?xml version="1.0"?><opnsense><system><hostname>fw</hostname>'
          b'<user><name>root</name><password>HASH-ONE</password></user></system>'
          b'<filter><rule uuid="r1"><descr>allow dns</descr></rule>'
          b'<rule uuid="r2"><descr>block rest</descr></rule></filter></opnsense>')
CONFIG2 = (CONFIG.replace(b"HASH-ONE", b"HASH-TWO")
           .replace(b"block rest", b"block everything else")
           .replace(b"</filter>", b'<rule uuid="r3"><descr>new ntp rule</descr></rule></filter>'))


class Fake(BaseHTTPRequestHandler):
    reply = (200, CONFIG, "application/xml")

    def log_message(self, *a):
        pass

    def do_GET(self):
        want = "Basic " + base64.b64encode(f"{KEY}:{SEC}".encode()).decode()
        if self.path != ob.ENDPOINT:
            code, body, ctype = 404, b'{"status":404}', "application/json"
        elif self.headers.get("Authorization") != want:
            code, body, ctype = 401, b"no", "text/plain"
        else:
            code, body, ctype = type(self).reply
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        Fake.reply = (200, CONFIG, "application/xml")
        self.tmp = tempfile.mkdtemp()
        self.out = os.path.join(self.tmp, "out")
        self.cred = os.path.join(self.tmp, "apikey.txt")
        self.write_cred(f"key={KEY}\n" + "sec" + f"ret={SEC}\n")

    def write_cred(self, text, mode=0o600):
        with open(self.cred, "w") as fh:
            fh.write(text)
        os.chmod(self.cred, mode)

    def go(self, **kw):
        kw.setdefault("allow_http", True)
        return ob.run(self.url, self.cred, self.out, **kw)


class TestBackup(Base):
    def test_first_copy_private_and_valid(self):
        msg = self.go()
        self.assertIn("first copy", msg)
        (name,) = ob.saved_files(self.out)
        mode = stat.S_IMODE(os.stat(os.path.join(self.out, name)).st_mode)
        self.assertEqual(mode, 0o600)
        with open(os.path.join(self.out, name), "rb") as fh:
            self.assertEqual(fh.read(), CONFIG)

    def test_unchanged_writes_nothing(self):
        self.go()
        self.assertIn("unchanged", self.go())
        self.assertEqual(len(ob.saved_files(self.out)), 1)

    def test_change_summary_hides_secrets(self):
        self.go(now=datetime(2026, 1, 1, tzinfo=timezone.utc))
        Fake.reply = (200, CONFIG2, "application/xml")
        msg = self.go(now=datetime(2026, 1, 2, tzinfo=timezone.utc))
        self.assertIn("+1 -0 ~", msg)
        self.assertIn("new ntp rule", msg)
        self.assertIn("block rest", msg)                 # old and new value of a non-secret field
        self.assertIn("password (value not shown)", msg)
        self.assertNotIn("HASH-ONE", msg)
        self.assertNotIn("HASH-TWO", msg)
        self.assertEqual(len(ob.saved_files(self.out)), 2)

    def test_prune_keeps_newest(self):
        for day in (1, 2, 3):
            Fake.reply = (200, CONFIG.replace(b"fw", b"fw%d" % day), "application/xml")
            self.go(keep=2, now=datetime(2026, 1, day, tzinfo=timezone.utc))
        files = ob.saved_files(self.out)
        self.assertEqual(len(files), 2)
        self.assertTrue(files[0].startswith("opnsense-config-20260102"))

    def test_bad_credentials(self):
        self.write_cred(f"key={KEY}\n" + "sec" + "ret=wrong\n")
        with self.assertRaisesRegex(ob.BackupError, "HTTP 401"):
            self.go()
        self.assertEqual(ob.saved_files(self.out), [])

    def test_credential_file_must_be_private(self):
        self.write_cred(f"key={KEY}\n" + "sec" + f"ret={SEC}\n", mode=0o644)
        with self.assertRaisesRegex(ob.BackupError, "chmod 600"):
            self.go()

    def test_credential_file_needs_both_lines(self):
        self.write_cred(f"key={KEY}\n")
        with self.assertRaisesRegex(ob.BackupError, "key=.*secret="):
            self.go()

    def test_error_text_never_contains_the_credentials(self):
        self.write_cred(f"key={KEY}\n" + "sec" + "ret=wrong\n")
        try:
            self.go()
        except ob.BackupError as e:
            self.assertNotIn(KEY, str(e))
            self.assertNotIn("wrong", str(e))

    def test_non_config_responses_rejected(self):
        for body in (b'{"errorMessage":"Unexpected error"}', b"<html><body>login</body></html>",
                     b"<other><x/></other>"):
            Fake.reply = (200, body, "text/plain")
            with self.assertRaises(ob.BackupError):
                self.go()
        self.assertEqual(ob.saved_files(self.out), [])

    def test_entity_declarations_rejected(self):
        Fake.reply = (200, b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><opnsense/>', "application/xml")
        with self.assertRaisesRegex(ob.BackupError, "DTD or entity"):
            self.go()

    def test_server_error_hint(self):
        Fake.reply = (500, b"{}", "application/json")
        with self.assertRaisesRegex(ob.BackupError, "HTTP 500.*privileges"):
            self.go()

    def test_plain_http_refused_by_default(self):
        with self.assertRaisesRegex(ob.BackupError, "plain http"):
            ob.run(self.url, self.cred, self.out)

    def test_unreachable_host(self):
        with self.assertRaisesRegex(ob.BackupError, "cannot reach"):
            ob.run("http://127.0.0.1:1", self.cred, self.out, allow_http=True, timeout=2)

    def test_cli_exit_codes(self):
        base = ["--url", self.url, "--cred-file", self.cred, "--out-dir", self.out, "--allow-http"]
        self.assertEqual(ob.main(base), 0)
        Fake.reply = (200, b"nope", "text/plain")
        self.assertEqual(ob.main(base), 2)


class TestFlatten(unittest.TestCase):
    def test_uuid_keys_survive_reordering(self):
        a = ob.flatten(ob.parse_config(CONFIG))
        swapped = CONFIG.replace(b'<rule uuid="r1"><descr>allow dns</descr></rule><rule uuid="r2"><descr>block rest</descr></rule>',
                                 b'<rule uuid="r2"><descr>block rest</descr></rule><rule uuid="r1"><descr>allow dns</descr></rule>')
        b2 = ob.flatten(ob.parse_config(swapped))
        self.assertEqual(ob.diff(a, b2), ([], [], []))

    def test_secretish(self):
        self.assertTrue(ob.secretish("opnsense/system/user/password"))
        self.assertTrue(ob.secretish("opnsense/ipsec/psk"))
        self.assertFalse(ob.secretish("opnsense/system/hostname"))


if __name__ == "__main__":
    unittest.main()
