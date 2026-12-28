import os, sys, unittest
sys.path.insert(0, os.path.dirname(__file__))
import eml_triage as m

BAD = b"""From: "Payroll" <hr@example.com>
Reply-To: payroll-help@example.net
Return-Path: <bounce@example.org>
Authentication-Results: mx.example.org; spf=fail smtp.mailfrom=example.org; dkim=none; dmarc=fail
Received: from a by b; Mon, 5 Jan 2026 09:00:00 +0000
Subject: Update your direct deposit
MIME-Version: 1.0
Content-Type: multipart/mixed; boundary=XX

--XX
Content-Type: text/html; charset=utf-8

<p>Click <a href="http://bit.ly/abc123">https://portal.example-corp.com/login</a> or
<a href="http://203.0.113.9/x">here</a></p>
--XX
Content-Type: application/octet-stream; name="invoice.pdf.exe"
Content-Disposition: attachment; filename="invoice.pdf.exe"
Content-Transfer-Encoding: base64

QUJD
--XX--
"""
GOOD = b"""From: Alice <alice@example.org>
Return-Path: <alice@example.org>
Authentication-Results: mx.example.org; spf=pass; dkim=pass; dmarc=pass
Subject: Lunch
Content-Type: text/plain

See you at noon.
"""

def rules(raw):
    return {f["rule"] for f in m.analyse(raw)[1]}

class T(unittest.TestCase):
    def test_bad_message(self):
        r = rules(BAD)
        for x in ("REPLY-TO-MISMATCH", "SPF-FAIL", "DMARC-FAIL", "SUSPICIOUS-LINK", "DOUBLE-EXTENSION"):
            self.assertIn(x, r)
    def test_link_text_mismatch_and_raw_ip(self):
        details = " ".join(f["detail"] for f in m.analyse(BAD)[1] if f["rule"] == "SUSPICIOUS-LINK")
        self.assertIn("text shows", details); self.assertIn("raw IP", details)
        self.assertNotIn("http://", details)  # printed defanged
    def test_attachment_hash(self):
        att = m.analyse(BAD)[0]["attachments"][0]
        self.assertEqual(att["sha256"], "b5d4045c3f466fa91fe2cc6abe79232a1a57cdf104f7a26e716e0a1e2789df78")
    def test_clean_message(self):
        self.assertEqual(rules(GOOD), set())
    def test_missing_auth_results(self):
        self.assertIn("NO-AUTH-RESULTS", rules(b"From: a@example.org\nSubject: x\n\nhi\n"))
    def test_display_name_spoof(self):
        self.assertIn("DISPLAY-NAME-SPOOF", rules(b'From: "ceo@example.org" <x@example.net>\nSubject: x\n\nhi\n'))
    def test_exit_codes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            for name, raw, code in (("bad.eml", BAD, 1), ("good.eml", GOOD, 0)):
                p = os.path.join(d, name)
                with open(p, "wb") as fh:
                    fh.write(raw)
                self.assertEqual(m.main([p]), code)
        self.assertEqual(m.main(["/nonexistent.eml"]), 2)

if __name__ == "__main__":
    unittest.main()
