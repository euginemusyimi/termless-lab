import http.server, json, os, sys, tempfile, threading, unittest
sys.path.insert(0, os.path.dirname(__file__))
import vt_lookup as m

KEY = "k" * 40
H = "a" * 64

class Handler(http.server.BaseHTTPRequestHandler):
    seen = []
    def do_GET(self):
        Handler.seen.append((self.path, self.headers.get("x-apikey")))
        if self.path.endswith("b" * 64):
            self.send_response(404); self.end_headers(); return
        if self.path.endswith("c" * 64):
            self.send_response(429); self.end_headers(); return
        body = json.dumps({"data": {"attributes": {"meaningful_name": "x.exe", "type_description": "Win32 EXE",
              "last_analysis_stats": {"malicious": 5, "suspicious": 1, "harmless": 0, "undetected": 60}}}}).encode()
        self.send_response(200); self.send_header("content-type", "application/json"); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass

class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_port}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close()
    def keyfile(self, d, text=KEY, mode=0o600):
        p = os.path.join(d, "k")
        with open(p, "w") as fh:
            fh.write(text)
        os.chmod(p, mode)
        return p
    def test_found(self):
        r = m.lookup(H, KEY, self.base, allow_http=True)
        self.assertEqual((r["found"], r["malicious"], r["suspicious"]), (True, 5, 1))
        self.assertEqual(Handler.seen[-1], (f"/files/{H}", KEY))
    def test_not_found(self):
        self.assertFalse(m.lookup("b" * 64, KEY, self.base, allow_http=True)["found"])
    def test_rate_limit_error(self):
        with self.assertRaises(m.VTError) as c: m.lookup("c" * 64, KEY, self.base, allow_http=True)
        self.assertIn("429", str(c.exception))
    def test_rejects_non_hash(self):
        with self.assertRaises(m.VTError): m.lookup("not-a-hash", KEY)
    def test_rejects_plain_http_by_default(self):
        with self.assertRaises(m.VTError): m.lookup(H, KEY, self.base)
    def test_key_file_perms(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(m.VTError): m.read_key(self.keyfile(d, mode=0o644))
            self.assertEqual(m.read_key(self.keyfile(d, "apikey=" + KEY + "\n")), KEY)
            with self.assertRaises(m.VTError): m.read_key(self.keyfile(d, "short"))
    def test_cli_exit_codes_and_no_key_in_output(self):
        import io, contextlib
        with tempfile.TemporaryDirectory() as d:
            kf = self.keyfile(d)
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(m.main([H, "--cred-file", kf, "--base-url", self.base, "--allow-http"]), 1)
                self.assertEqual(m.main(["b" * 64, "--cred-file", kf, "--base-url", self.base, "--allow-http"]), 0)
                self.assertEqual(m.main(["c" * 64, "--cred-file", kf, "--base-url", self.base, "--allow-http"]), 2)
            self.assertNotIn(KEY, out.getvalue() + err.getvalue())
            self.assertIn("not a clean verdict", out.getvalue())
    def test_delay_between_lookups(self):
        import unittest.mock as mock
        with tempfile.TemporaryDirectory() as d, mock.patch("vt_lookup.time.sleep") as sl:
            m.main([H, H, "--cred-file", self.keyfile(d), "--base-url", self.base, "--allow-http", "--delay", "16"])
            sl.assert_called_once_with(16.0)

if __name__ == "__main__":
    unittest.main()
