#!/usr/bin/env python3
"""pcap_builder.py - build tiny SYNTHETIC captures for tests and practice.

Nothing here is a real capture: every address is a documentation or lab-range address
and every MAC is made up. `python3 pcap_builder.py samples/lab-sample.pcap` writes the
practice capture used by the "decode a capture" exercise.
"""
import struct
import sys

M = lambda n: bytes([0x02, 0, 0, 0, 0, n])          # locally administered fake MACs
BCAST = b"\xff" * 6


def ip_b(s):
    return bytes(int(x) for x in s.split("."))


def eth(dst, src, etype, payload, vlan=None):
    tag = struct.pack("!HH", 0x8100, vlan) if vlan else b""
    return dst + src + tag + struct.pack("!H", etype) + payload


def ipv4(src, dst, proto, payload, ttl=64, ident=1):
    hdr = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(payload), ident, 0, ttl, proto, 0, ip_b(src), ip_b(dst))
    return hdr + payload


def tcp(sport, dport, flags, seq=1000):
    return struct.pack("!HHIIBBHHH", sport, dport, seq, 0, 0x50, flags, 8192, 0, 0)


def udp(sport, dport, payload=b""):
    return struct.pack("!HHHH", sport, dport, 8 + len(payload), 0) + payload


def icmp(t, code=0, ident=1, seq=1):
    return struct.pack("!BBHHH", t, code, 0, ident, seq) + b"abcdefgh"


def arp(op, sha, spa, tpa, tha=b"\x00" * 6):
    return struct.pack("!HHBBH6s4s6s4s", 1, 0x0800, 6, 4, op, sha, ip_b(spa), tha, ip_b(tpa))


def dns(txid, name, response=False, rcode=0, qtype=1):
    q = b"".join(bytes([len(x)]) + x.encode() for x in name.split(".")) + b"\x00" + struct.pack("!HH", qtype, 1)
    flags = (0x8180 if response else 0x0100) | rcode
    return struct.pack("!HHHHHH", txid, flags, 1, 0, 0, 0) + q


def dhcp(xid, client_mac, msg_type):
    boot = struct.pack("!BBBBIHH4s4s4s4s", 1 if msg_type in (1, 3) else 2, 1, 6, 0, xid, 0, 0, b"\0" * 4, b"\0" * 4, b"\0" * 4, b"\0" * 4)
    boot += client_mac + b"\0" * 10 + b"\0" * 192 + b"\x63\x82\x53\x63" + bytes([53, 1, msg_type, 255])
    return boot


def pcap(frames, linktype=1, t0=1_700_000_000.0, nano=False):
    out = struct.pack("<IHHiIII", 0xA1B23C4D if nano else 0xA1B2C3D4, 2, 4, 0, 0, 65535, linktype)
    for i, fr in enumerate(frames):
        t = t0 + i * 0.01
        sec = int(t)
        frac = int(round((t - sec) * (1e9 if nano else 1e6)))
        out += struct.pack("<IIII", sec, frac, len(fr), len(fr)) + fr
    return out


def pcapng(frames, linktype=1, t0=1_700_000_000.0):
    def block(btype, body):
        body += b"\0" * (-len(body) % 4)
        return struct.pack("<II", btype, len(body) + 12) + body + struct.pack("<I", len(body) + 12)
    shb = block(0x0A0D0D0A, struct.pack("<IHHq", 0x1A2B3C4D, 1, 0, -1))
    idb = block(1, struct.pack("<HHI", linktype, 0, 65535))
    out = shb + idb
    for i, fr in enumerate(frames):
        ticks = int((t0 + i * 0.01) * 1e6)
        out += block(6, struct.pack("<IIIII", 0, ticks >> 32, ticks & 0xFFFFFFFF, len(fr), len(fr)) + fr)
    return out


def lab_sample():
    """A made-up 20-packet story on VLAN 30. See docs/plans/network-projects.md."""
    c, gw, dc = "10.10.30.50", "10.10.30.1", "10.10.20.10"
    cm, gm, dm = M(0x50), M(0x01), M(0x10)
    f = []
    v = 30
    f.append(eth(BCAST, cm, 0x0806, arp(1, cm, c, gw), v))                       # who has gateway
    f.append(eth(cm, gm, 0x0806, arp(2, gm, gw, c, cm), v))                       # answered
    f.append(eth(BCAST, cm, 0x0806, arp(1, cm, c, "10.10.30.99"), v))             # nobody home
    f.append(eth(gm, cm, 0x0800, ipv4(c, gw, 17, udp(40001, 53, dns(7, "dc01.termlesssolution.local"))), v))
    f.append(eth(cm, gm, 0x0800, ipv4(gw, c, 17, udp(53, 40001, dns(7, "dc01.termlesssolution.local", True))), v))
    f.append(eth(gm, cm, 0x0800, ipv4(c, gw, 17, udp(40002, 53, dns(8, "fileserver.termlesssolution.local"))), v))
    f.append(eth(cm, gm, 0x0800, ipv4(gw, c, 17, udp(53, 40002, dns(8, "fileserver.termlesssolution.local", True, 3))), v))
    f.append(eth(gm, cm, 0x0800, ipv4(c, "10.10.20.50", 6, tcp(50111, 445, 0x02)), v))          # SYN, no answer
    f.append(eth(gm, cm, 0x0800, ipv4(c, dc, 6, tcp(50112, 389, 0x02)), v))
    f.append(eth(cm, gm, 0x0800, ipv4(dc, c, 6, tcp(389, 50112, 0x12), ttl=127), v))
    f.append(eth(gm, cm, 0x0800, ipv4(c, dc, 6, tcp(50112, 389, 0x10)), v))
    f.append(eth(gm, cm, 0x0800, ipv4(c, "10.10.20.60", 6, tcp(50113, 3389, 0x02)), v))      # SYN, refused
    f.append(eth(cm, gm, 0x0800, ipv4("10.10.20.60", c, 6, tcp(3389, 50113, 0x14), ttl=127), v))
    f.append(eth(gm, cm, 0x0800, ipv4(c, gw, 17, udp(50123, 123, b"\x1b" + b"\0" * 47)), v))  # NTP, no reply
    f.append(eth(gm, cm, 0x0800, ipv4(c, "10.10.20.10", 1, icmp(8, 0, 4, 1)), v))
    f.append(eth(cm, gm, 0x0800, ipv4("10.10.20.10", c, 1, icmp(0, 0, 4, 1), ttl=127), v))
    f.append(eth(gm, cm, 0x0800, ipv4(c, "10.10.40.20", 1, icmp(8, 0, 4, 2)), v))
    f.append(eth(cm, gm, 0x0800, ipv4(gw, c, 1, icmp(3, 13, 0, 0)), v))                         # admin prohibited
    other = M(0x77)
    f.append(eth(BCAST, other, 0x0800, ipv4("0.0.0.0", "255.255.255.255", 17, udp(68, 67, dhcp(0xABCD, other, 1))), v))
    f.append(eth(BCAST, other, 0x0800, ipv4("0.0.0.0", "255.255.255.255", 17, udp(68, 67, dhcp(0xABCD, other, 1))), v))
    return f


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: pcap_builder.py OUTFILE.pcap")
    with open(sys.argv[1], "wb") as fh:
        fh.write(pcap(lab_sample()))
    print("wrote", sys.argv[1])
