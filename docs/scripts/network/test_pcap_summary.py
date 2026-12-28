import os
import tempfile
import unittest

import pcap_builder as b
import pcap_summary as ps

C, S, GW = "10.10.30.50", "10.10.20.10", "10.10.30.1"
CM, SM = b.M(0x50), b.M(0x10)


def frames_of(raw):
    return list(ps.read_capture(raw))


def rules(frames, **kw):
    _s, findings, _p = ps.analyse(frames)
    return [f["rule"] for f in findings]


def e(payload, vlan=None):
    return b.eth(SM, CM, 0x0800, payload, vlan)


class TestReaders(unittest.TestCase):
    def setUp(self):
        self.fr = [e(b.ipv4(C, S, 1, b.icmp(8, 0, 1, 1)), vlan=30)]

    def test_classic_micro_and_nano(self):
        for nano in (False, True):
            got = frames_of(b.pcap(self.fr, nano=nano))
            self.assertEqual(len(got), 1)
            self.assertAlmostEqual(got[0][0], 1_700_000_000.0, places=3)

    def test_pcapng(self):
        got = frames_of(b.pcapng(self.fr + self.fr))
        self.assertEqual(len(got), 2)
        self.assertAlmostEqual(got[1][0] - got[0][0], 0.01, places=4)
        s, _f, p = ps.analyse(got)
        self.assertEqual(s["vlans"], [30])
        self.assertEqual(p[0]["ip_src"], C)

    def test_garbage_and_short(self):
        with self.assertRaises(ps.CaptureError):
            frames_of(b"x" * 40)
        with self.assertRaises(ps.CaptureError):
            frames_of(b"abc")

    def test_truncated_record_is_ignored(self):
        raw = b.pcap(self.fr)[:-5]
        self.assertEqual(len(frames_of(raw)), 1)   # reader keeps what it can

    def test_linux_cooked_capture(self):
        sll = b"\0" * 14 + b"\x08\x00" + b.ipv4(C, S, 1, b.icmp(8, 0, 1, 1))
        _s, _f, p = ps.analyse(frames_of(b.pcap([sll], linktype=113)))
        self.assertEqual(p[0]["ip_dst"], S)

    def test_unsupported_linktype_counted(self):
        s, _f, p = ps.analyse(frames_of(b.pcap([b"\0" * 30], linktype=101)))
        self.assertEqual((s["packets"], s["unsupported_frames"]), (0, 1))


class TestFindings(unittest.TestCase):
    def cap(self, *fr):
        return frames_of(b.pcap(list(fr)))

    def test_answered_things_are_quiet(self):
        fr = self.cap(
            b.eth(b.BCAST, CM, 0x0806, b.arp(1, CM, C, GW)),
            b.eth(CM, b.M(1), 0x0806, b.arp(2, b.M(1), GW, C, CM)),
            e(b.ipv4(C, S, 1, b.icmp(8, 0, 9, 1))), e(b.ipv4(S, C, 1, b.icmp(0, 0, 9, 1))),
            e(b.ipv4(C, S, 6, b.tcp(5000, 80, 0x02))), e(b.ipv4(S, C, 6, b.tcp(80, 5000, 0x12))),
            e(b.ipv4(C, GW, 17, b.udp(4000, 53, b.dns(1, "a.test")))),
            e(b.ipv4(GW, C, 17, b.udp(53, 4000, b.dns(1, "a.test", True)))),
            e(b.ipv4(C, GW, 17, b.udp(4001, 123, b"\x1b" + b"\0" * 47))),
            e(b.ipv4(GW, C, 17, b.udp(123, 4001, b"\x1c" + b"\0" * 47))),
        )
        self.assertEqual(rules(fr), [])

    def test_each_unanswered_request(self):
        fr = self.cap(
            b.eth(b.BCAST, CM, 0x0806, b.arp(1, CM, C, "10.10.30.99")),
            e(b.ipv4(C, S, 1, b.icmp(8, 0, 9, 1))),
            e(b.ipv4(C, S, 6, b.tcp(5000, 445, 0x02))),
            e(b.ipv4(C, GW, 17, b.udp(4000, 53, b.dns(1, "a.test")))),
            e(b.ipv4(C, GW, 17, b.udp(4001, 123, b"\x1b" + b"\0" * 47))),
        )
        self.assertEqual(sorted(rules(fr)), ["ARP-NO-REPLY", "DNS-NO-REPLY", "ICMP-NO-REPLY", "NTP-NO-REPLY", "TCP-SYN-NO-REPLY"])

    def test_refused_is_not_dropped(self):
        fr = self.cap(e(b.ipv4(C, S, 6, b.tcp(5000, 22, 0x02))), e(b.ipv4(S, C, 6, b.tcp(22, 5000, 0x14))))
        self.assertEqual(rules(fr), ["TCP-REFUSED"])

    def test_dns_error_codes(self):
        fr = self.cap(e(b.ipv4(C, GW, 17, b.udp(4000, 53, b.dns(2, "x.test")))),
                      e(b.ipv4(GW, C, 17, b.udp(53, 4000, b.dns(2, "x.test", True, 3)))))
        self.assertEqual(rules(fr), ["DNS-NXDOMAIN"])

    def test_dhcp_stages(self):
        bc = lambda t, x: b.eth(b.BCAST, CM, 0x0800, b.ipv4("0.0.0.0", "255.255.255.255", 17, b.udp(68, 67, b.dhcp(x, CM, t))), 30)
        self.assertEqual(rules(self.cap(bc(1, 1))), ["DHCP-NO-OFFER"])
        self.assertEqual(rules(self.cap(bc(1, 2), bc(2, 2), bc(3, 2), bc(5, 2))), [])
        self.assertEqual(rules(self.cap(bc(1, 3), bc(2, 3), bc(3, 3))), ["DHCP-NO-ACK"])
        self.assertIn("DHCP-NAK", rules(self.cap(bc(1, 4), bc(2, 4), bc(3, 4), bc(6, 4))))

    def test_icmp_errors_reported(self):
        fr = self.cap(e(b.ipv4(GW, C, 1, b.icmp(11, 0))), e(b.ipv4(GW, C, 1, b.icmp(3, 13))))
        self.assertEqual(sorted(rules(fr)), ["ICMP-TTL-EXCEEDED", "ICMP-UNREACHABLE"])

    def test_ipv6_and_odd_ethertypes_counted_not_decoded(self):
        s, f, _p = ps.analyse(self.cap(b.eth(SM, CM, 0x86DD, b"\0" * 40), b.eth(SM, CM, 0x88CC, b"\0" * 20)))
        self.assertEqual(s["protocols"], {"ipv6": 1, "ethertype-0x88cc": 1})
        self.assertEqual(f, [])


class TestSampleAndCli(unittest.TestCase):
    def test_sample_story(self):
        _s, findings, _p = ps.analyse(frames_of(b.pcap(b.lab_sample())))
        self.assertEqual(sorted(f["rule"] for f in findings),
                         sorted(["ARP-NO-REPLY", "TCP-SYN-NO-REPLY", "TCP-REFUSED", "NTP-NO-REPLY", "ICMP-NO-REPLY",
                                 "ICMP-UNREACHABLE", "DHCP-NO-OFFER", "DNS-NXDOMAIN"]))

    def test_committed_sample_matches_builder(self):
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "samples", "lab-sample.pcap"), "rb") as fh:
            self.assertEqual(fh.read(), b.pcap(b.lab_sample()))

    def test_cli(self):
        with tempfile.NamedTemporaryFile(suffix=".pcap", delete=False) as t:
            t.write(b.pcap(b.lab_sample()))
        try:
            self.assertEqual(ps.main([t.name, "--list", "3"]), 0)
            self.assertEqual(ps.main([t.name, "--format", "json"]), 0)
            self.assertEqual(ps.main(["/nonexistent.pcap"]), 2)
        finally:
            os.unlink(t.name)


if __name__ == "__main__":
    unittest.main()
