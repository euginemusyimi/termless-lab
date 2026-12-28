import unittest
from redact_config import redact


class RedactTests(unittest.TestCase):
    def test_xml_secrets(self):
        out, c = redact("<user><password>$2y$10$abcdef</password><apikey>AbCdEf123</apikey></user>")
        self.assertNotIn("abcdef", out.lower().replace("redacted", ""))
        self.assertNotIn("AbCdEf123", out)
        self.assertIn("<password>[REDACTED]</password>", out)

    def test_pem_block(self):
        out, _ = redact("x\n-----BEGIN PRIVATE KEY-----\nMIIabc\n-----END PRIVATE KEY-----\ny")  # scan:ignore (fictional test value)
        self.assertNotIn("MIIabc", out)
        self.assertIn("[REDACTED-PEM-BLOCK]", out)

    def test_cisco_lines(self):
        txt = "enable secret 5 $1$abcd$xyz\nusername admin privilege 15 secret 9 HASHVALUE\nsnmp-server community S3cr3t RO\n"
        out, _ = redact(txt)
        for leaked in ("$1$abcd$xyz", "HASHVALUE", "S3cr3t"):
            self.assertNotIn(leaked, out)

    def test_keys_and_tokens(self):
        out, c = redact("key sk-ant-api03-AAAAAAAAAAAAAAAAAAAA and ghp_" + "A" * 30)
        self.assertNotIn("sk-ant-api03", out)
        self.assertNotIn("ghp_AAAA", out)
        self.assertEqual(c["api-key"], 2)

    def test_ip_handling(self):
        out, _ = redact("lan 10.10.20.1 mask 255.255.255.0 wan 203.0.113.45 and 8.8.8.8")
        self.assertIn("10.10.20.1", out)
        self.assertIn("255.255.255.0", out)
        self.assertNotIn("203.0.113.45", out)
        self.assertNotIn("8.8.8.8", out)

    def test_identifiers(self):
        out, _ = redact("aa:bb:cc:dd:ee:ff 0011.2233.4455 me@example.com 123e4567-e89b-12d3-a456-426614174000")  # scan:ignore (fictional test value)
        for leaked in ("aa:bb:cc", "0011.2233", "me@example.com", "123e4567"):
            self.assertNotIn(leaked, out)

    def test_plain_text_untouched(self):
        txt = "Block SERVERS to other VLANs, udp 123, vlan 20\n"
        out, c = redact(txt)
        self.assertEqual(out, txt)
        self.assertEqual(sum(c.values()), 0)

    def test_env_style(self):
        out, _ = redact("ANTHROPIC_API_KEY=sk-ant-xxxxxxxxxxxxxxxx\nDB_PASSWORD: hunter2\nname: lab\n")  # scan:ignore (fictional test value)
        self.assertNotIn("hunter2", out)
        self.assertIn("name: lab", out)

    def test_secret_mid_line(self):
        out, _ = redact("wan up password: hunter2 and token=abc123def user=bob")  # scan:ignore (fictional test value)
        self.assertNotIn("hunter2", out)
        self.assertNotIn("abc123def", out)
        self.assertIn("user=bob", out)


if __name__ == "__main__":
    unittest.main()
