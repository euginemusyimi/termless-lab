#!/usr/bin/env python3
"""pcap_summary.py - read a packet capture and say who talked, and what went unanswered.

Reads classic pcap (tcpdump -w) and pcapng (Wireshark, dumpcap) files with Ethernet
(link type 1) or Linux "cooked" (link type 113, from tcpdump -i any) framing.
Understands VLAN tags, ARP, IPv4, ICMP, TCP, UDP, DNS, DHCP and NTP ports.
IPv6 and other protocols are counted but not decoded.

It reports requests that have no reply *inside this capture*: a capture that starts or
stops mid-conversation, or that was taken on only one side of a device, will show these
too, so a finding is a pointer to the packets, not a verdict. Use --list to see them.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from collections import Counter, defaultdict

DNS_RCODES = {0: "NOERROR", 1: "FORMERR", 2: "SERVFAIL", 3: "NXDOMAIN", 4: "NOTIMP", 5: "REFUSED"}
DNS_TYPES = {1: "A", 2: "NS", 5: "CNAME", 6: "SOA", 12: "PTR", 15: "MX", 16: "TXT", 28: "AAAA", 33: "SRV", 65: "HTTPS"}
DHCP_TYPES = {1: "DISCOVER", 2: "OFFER", 3: "REQUEST", 4: "DECLINE", 5: "ACK", 6: "NAK", 7: "RELEASE", 8: "INFORM"}
TCP_FLAGS = [(0x02, "S"), (0x10, "A"), (0x01, "F"), (0x04, "R"), (0x08, "P"), (0x20, "U")]


class CaptureError(Exception):
    pass


# ---------------------------------------------------------------- file readers
def read_capture(data: bytes):
    """Yield (timestamp_seconds, linktype, frame_bytes)."""
    if len(data) < 12:
        raise CaptureError("file too short to be a capture")
    if data[:4] == b"\x0a\x0d\x0d\x0a":
        yield from _read_pcapng(data)
        return
    magics = {b"\xd4\xc3\xb2\xa1": ("<", 1e-6), b"\xa1\xb2\xc3\xd4": (">", 1e-6),
              b"\x4d\x3c\xb2\xa1": ("<", 1e-9), b"\xa1\xb2\x3c\x4d": (">", 1e-9)}
    if data[:4] not in magics:
        raise CaptureError("not a pcap or pcapng file")
    end, res = magics[data[:4]]
    if len(data) < 24:
        raise CaptureError("truncated pcap header")
    linktype = struct.unpack(end + "I", data[20:24])[0]
    pos = 24
    while pos + 16 <= len(data):
        sec, frac, incl, _orig = struct.unpack(end + "IIII", data[pos:pos + 16])
        pos += 16
        frame = data[pos:pos + incl]
        pos += incl
        yield sec + frac * res, linktype, frame


def _read_pcapng(data: bytes):
    end = "<"
    ifaces = []          # (linktype, resolution)
    pos = 0
    while pos + 12 <= len(data):
        if data[pos:pos + 4] == b"\x0a\x0d\x0d\x0a":
            magic = data[pos + 8:pos + 12]
            end = "<" if magic == b"\x4d\x3c\x2b\x1a" else ">"
            ifaces = []
        btype, blen = struct.unpack(end + "II", data[pos:pos + 8])
        if blen < 12 or pos + blen > len(data):
            break
        body = data[pos + 8:pos + blen - 4]
        if btype == 1 and len(body) >= 8:                       # interface description
            linktype = struct.unpack(end + "H", body[:2])[0]
            res, opt = 1e-6, body[8:]
            while len(opt) >= 4:
                code, olen = struct.unpack(end + "HH", opt[:4])
                if code == 0:
                    break
                if code == 9 and olen >= 1:                     # if_tsresol
                    v = opt[4]
                    res = 2.0 ** -(v & 0x7F) if v & 0x80 else 10.0 ** -v
                opt = opt[4 + ((olen + 3) & ~3):]
            ifaces.append((linktype, res))
        elif btype == 6 and len(body) >= 20:                    # enhanced packet
            iface, hi, lo, cap, _orig = struct.unpack(end + "IIIII", body[:20])
            if iface < len(ifaces):
                lt, res = ifaces[iface]
                yield ((hi << 32) | lo) * res, lt, body[20:20 + cap]
        pos += blen


# ---------------------------------------------------------------- decoding
def mac(b: bytes) -> str:
    return ":".join(f"{x:02x}" for x in b)


def ip4(b: bytes) -> str:
    return ".".join(str(x) for x in b)


def parse_dns(payload: bytes):
    if len(payload) < 12:
        return None
    txid, flags, qd = struct.unpack("!HHH", payload[:6])
    qname, pos, hops = [], 12, 0
    while pos < len(payload) and hops < 64:
        n = payload[pos]
        if n == 0:
            pos += 1
            break
        if n & 0xC0:
            break
        qname.append(payload[pos + 1:pos + 1 + n].decode("ascii", "replace"))
        pos += 1 + n
        hops += 1
    qtype = struct.unpack("!H", payload[pos:pos + 2])[0] if qd and pos + 2 <= len(payload) else 0
    return dict(txid=txid, response=bool(flags & 0x8000), rcode=flags & 0x0F,
                name=".".join(qname), qtype=DNS_TYPES.get(qtype, str(qtype)))


def parse_dhcp(payload: bytes):
    if len(payload) < 241 or payload[236:240] != b"\x63\x82\x53\x63":
        return None
    xid = struct.unpack("!I", payload[4:8])[0]
    mtype, pos = None, 240
    while pos < len(payload):
        opt = payload[pos]
        if opt == 255:
            break
        if opt == 0:
            pos += 1
            continue
        if pos + 1 >= len(payload):
            break
        olen = payload[pos + 1]
        if opt == 53 and olen == 1 and pos + 2 < len(payload):
            mtype = payload[pos + 2]
        pos += 2 + olen
    return dict(xid=xid, client=mac(payload[28:34]), type=DHCP_TYPES.get(mtype, str(mtype)))


def decode(linktype: int, frame: bytes):
    """Return a dict describing the frame, or None if the link type is unsupported."""
    p = {"len": len(frame), "vlans": [], "l3": None}
    if linktype == 1:
        if len(frame) < 14:
            return p
        p["dst"], p["src"] = mac(frame[0:6]), mac(frame[6:12])
        etype, off = struct.unpack("!H", frame[12:14])[0], 14
        while etype in (0x8100, 0x88A8) and len(frame) >= off + 4:
            p["vlans"].append(struct.unpack("!H", frame[off:off + 2])[0] & 0x0FFF)
            etype = struct.unpack("!H", frame[off + 2:off + 4])[0]
            off += 4
    elif linktype == 113:
        if len(frame) < 16:
            return p
        etype, off = struct.unpack("!H", frame[14:16])[0], 16
        p["src"] = p["dst"] = "-"
    else:
        return None
    body = frame[off:]
    if etype == 0x0806 and len(body) >= 28:
        op = struct.unpack("!H", body[6:8])[0]
        p.update(l3="arp", arp_op=op, arp_sha=mac(body[8:14]), arp_spa=ip4(body[14:18]), arp_tpa=ip4(body[24:28]))
    elif etype == 0x0800 and len(body) >= 20:
        ihl = (body[0] & 0x0F) * 4
        proto, ttl = body[9], body[8]
        frag = struct.unpack("!H", body[6:8])[0] & 0x1FFF
        p.update(l3="ip", ip_src=ip4(body[12:16]), ip_dst=ip4(body[16:20]), ttl=ttl, proto=proto,
                 ip_id=struct.unpack("!H", body[4:6])[0], l4=None)
        seg = body[ihl:]
        if frag == 0 and proto == 6 and len(seg) >= 20:
            p.update(l4="tcp", sport=struct.unpack("!H", seg[0:2])[0], dport=struct.unpack("!H", seg[2:4])[0],
                     seq=struct.unpack("!I", seg[4:8])[0], flags=seg[13])
        elif frag == 0 and proto == 17 and len(seg) >= 8:
            p.update(l4="udp", sport=struct.unpack("!H", seg[0:2])[0], dport=struct.unpack("!H", seg[2:4])[0])
            pay = seg[8:]
            if 53 in (p["sport"], p["dport"]):
                p["dns"] = parse_dns(pay)
            elif {p["sport"], p["dport"]} & {67, 68}:
                p["dhcp"] = parse_dhcp(pay)
        elif frag == 0 and proto == 1 and len(seg) >= 8:
            p.update(l4="icmp", icmp_type=seg[0], icmp_code=seg[1],
                     icmp_id=struct.unpack("!H", seg[4:6])[0], icmp_seq=struct.unpack("!H", seg[6:8])[0])
    elif etype == 0x86DD:
        p["l3"] = "ipv6"
    else:
        p["l3"] = f"ethertype-0x{etype:04x}"
    return p


# ---------------------------------------------------------------- analysis
def flags_str(f: int) -> str:
    return "".join(c for bit, c in TCP_FLAGS if f & bit) or "."


def label(p) -> str:
    if p.get("l4") in ("tcp", "udp"):
        return p["l4"]
    return p.get("l4") or p.get("l3") or "?"


def analyse(frames):
    """frames: iterable of (ts, linktype, bytes). Returns (summary, findings, packets)."""
    pkts, unsupported = [], 0
    for ts, lt, fr in frames:
        d = decode(lt, fr)
        if d is None:
            unsupported += 1
            continue
        d["ts"] = ts
        pkts.append(d)
    protos = Counter(label(p) for p in pkts)
    talkers = Counter((p["ip_src"], p["ip_dst"]) for p in pkts if p.get("l3") == "ip")
    vlans = sorted({v for p in pkts for v in p["vlans"]})
    findings = []

    # ARP: who-has with no is-at from the target
    asked, answered = {}, set()
    for i, p in enumerate(pkts):
        if p.get("l3") != "arp":
            continue
        if p["arp_op"] == 1:
            asked.setdefault((p["arp_spa"], p["arp_tpa"]), i)
        elif p["arp_op"] == 2:
            answered.add(p["arp_spa"])
    for (spa, tpa), i in asked.items():
        if tpa not in answered and spa != tpa:
            findings.append(dict(rule="ARP-NO-REPLY", packet=i, detail=f"{spa} asked who has {tpa}; nobody answered"))

    # ICMP echo
    echo_req, echo_rep = {}, set()
    for i, p in enumerate(pkts):
        if p.get("l4") != "icmp":
            continue
        t = p["icmp_type"]
        if t == 8:
            echo_req.setdefault((p["ip_src"], p["ip_dst"], p["icmp_id"], p["icmp_seq"]), i)
        elif t == 0:
            echo_rep.add((p["ip_dst"], p["ip_src"], p["icmp_id"], p["icmp_seq"]))
        elif t == 3:
            findings.append(dict(rule="ICMP-UNREACHABLE", packet=i,
                                 detail=f"{p['ip_src']} told {p['ip_dst']} destination unreachable (code {p['icmp_code']})"))
        elif t == 11:
            findings.append(dict(rule="ICMP-TTL-EXCEEDED", packet=i,
                                 detail=f"{p['ip_src']} dropped a packet for {p['ip_dst']} because its TTL ran out (normal in traceroute, a loop otherwise)"))
    for k, i in echo_req.items():
        if k not in echo_rep:
            findings.append(dict(rule="ICMP-NO-REPLY", packet=i, detail=f"echo request {k[0]} -> {k[1]} seq {k[3]} had no reply"))

    # TCP handshakes
    syn, synack, rst = {}, set(), set()
    for i, p in enumerate(pkts):
        if p.get("l4") != "tcp":
            continue
        f = p["flags"]
        flow = (p["ip_src"], p["sport"], p["ip_dst"], p["dport"])
        rev = (p["ip_dst"], p["dport"], p["ip_src"], p["sport"])
        if f & 0x02 and not f & 0x10:
            syn.setdefault(flow, i)
        elif f & 0x02 and f & 0x10:
            synack.add(rev)
        elif f & 0x04:
            rst.add(rev)
    for flow, i in syn.items():
        if flow in synack:
            continue
        what = (("TCP-REFUSED", "was refused with a reset (nothing listening, or a firewall that rejects)")
                if flow in rst else
                ("TCP-SYN-NO-REPLY", "got no answer (a firewall drop, a wrong route or a host that is down)"))
        findings.append(dict(rule=what[0], packet=i, detail=f"connection {flow[0]}:{flow[1]} -> {flow[2]}:{flow[3]} {what[1]}"))

    # DNS
    queries, replies = {}, set()
    rc = Counter()
    for i, p in enumerate(pkts):
        d = p.get("dns")
        if not d:
            continue
        if not d["response"]:
            queries.setdefault((d["txid"], p["ip_src"], p["ip_dst"]), (i, d))
        else:
            replies.add((d["txid"], p["ip_dst"], p["ip_src"]))
            if d["rcode"]:
                rc[(DNS_RCODES.get(d["rcode"], str(d["rcode"])), d["name"])] += 1
    for k, (i, d) in queries.items():
        if k not in replies:
            findings.append(dict(rule="DNS-NO-REPLY", packet=i, detail=f"{k[1]} asked {k[2]} for {d['name']} ({d['qtype']}) and got no reply"))
    for (code, name), n in sorted(rc.items()):
        findings.append(dict(rule=f"DNS-{code}", packet=None, detail=f"{n} answer(s) for {name or '(root)'} came back {code}"))

    # DHCP: DORA per transaction
    steps = defaultdict(list)
    first = {}
    for i, p in enumerate(pkts):
        d = p.get("dhcp")
        if d:
            steps[d["xid"]].append(d["type"])
            first.setdefault(d["xid"], (i, d["client"], p["vlans"]))
    for xid, seen in steps.items():
        i, client, vl = first[xid]
        tag = f" on VLAN {vl[0]}" if vl else ""
        if "DISCOVER" in seen and "OFFER" not in seen:
            findings.append(dict(rule="DHCP-NO-OFFER", packet=i, detail=f"client {client}{tag} sent DISCOVER and no server offered (wrong VLAN, no relay, or server down)"))
        elif "REQUEST" in seen and "ACK" not in seen and "NAK" not in seen:
            findings.append(dict(rule="DHCP-NO-ACK", packet=i, detail=f"client {client}{tag} sent REQUEST and got no ACK"))
        if "NAK" in seen:
            findings.append(dict(rule="DHCP-NAK", packet=i, detail=f"client {client}{tag} was refused its address (NAK)"))

    # NTP (UDP 123): request from a client port, reply from port 123 back to it
    ntp_req, ntp_rep = {}, set()
    for i, p in enumerate(pkts):
        if p.get("l4") != "udp":
            continue
        if p["dport"] == 123 and p["sport"] != 123:
            ntp_req.setdefault((p["ip_src"], p["sport"], p["ip_dst"]), i)
        elif p["sport"] == 123 and p["dport"] != 123:
            ntp_rep.add((p["ip_dst"], p["dport"], p["ip_src"]))
    for k, i in ntp_req.items():
        if k not in ntp_rep:
            findings.append(dict(rule="NTP-NO-REPLY", packet=i, detail=f"{k[0]} asked {k[2]} for the time and got no reply"))

    findings.sort(key=lambda f: (f["packet"] is None, f["packet"] or 0, f["rule"]))
    span = (pkts[-1]["ts"] - pkts[0]["ts"]) if pkts else 0.0
    summary = dict(packets=len(pkts), unsupported_frames=unsupported, seconds=round(span, 3),
                   vlans=vlans, protocols=dict(protos.most_common()),
                   top_pairs=[dict(src=s, dst=d, packets=n) for (s, d), n in talkers.most_common(5)])
    return summary, findings, pkts


def describe(i: int, p) -> str:
    base = f"#{i:<4} {p['ts']:.6f} "
    if "src" in p:
        base += f"{p['src']}>{p['dst']} "
    if p["vlans"]:
        base += "vlan " + ",".join(map(str, p["vlans"])) + " "
    if p.get("l3") == "arp":
        what = "who-has" if p["arp_op"] == 1 else "is-at" if p["arp_op"] == 2 else f"op{p['arp_op']}"
        return base + f"ARP {what} {p['arp_tpa']} tell {p['arp_spa']}"
    if p.get("l3") != "ip":
        return base + str(p.get("l3") or "?")
    s = f"{p['ip_src']} > {p['ip_dst']} ttl={p['ttl']} id={p['ip_id']} "
    if p.get("l4") == "tcp":
        s += f"TCP {p['sport']}>{p['dport']} [{flags_str(p['flags'])}] seq={p['seq']}"
    elif p.get("l4") == "udp":
        s += f"UDP {p['sport']}>{p['dport']}"
        if p.get("dns"):
            d = p["dns"]
            s += f" DNS {'reply ' + DNS_RCODES.get(d['rcode'], str(d['rcode'])) if d['response'] else 'query'} {d['name']} {d['qtype']}"
        if p.get("dhcp"):
            s += f" DHCP {p['dhcp']['type']}"
    elif p.get("l4") == "icmp":
        s += f"ICMP type={p['icmp_type']} code={p['icmp_code']} id={p['icmp_id']} seq={p['icmp_seq']}"
    else:
        s += f"proto {p['proto']}"
    return base + s


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Summarise a pcap or pcapng capture.")
    ap.add_argument("capture")
    ap.add_argument("--list", type=int, metavar="N", help="also print the first N decoded packets")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    a = ap.parse_args(argv)
    try:
        with open(a.capture, "rb") as fh:
            data = fh.read()
        summary, findings, pkts = analyse(read_capture(data))
    except (OSError, CaptureError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if a.format == "json":
        out = dict(summary=summary, findings=findings)
        if a.list:
            out["packets"] = [describe(i, p) for i, p in enumerate(pkts[:a.list])]
        print(json.dumps(out, indent=2))
        return 0
    s = summary
    print(f"{s['packets']} packets over {s['seconds']} s; VLAN tags seen: {s['vlans'] or 'none'}")
    if s["unsupported_frames"]:
        print(f"{s['unsupported_frames']} frame(s) skipped: unsupported link type")
    print("protocols: " + ", ".join(f"{k} {v}" for k, v in s["protocols"].items()))
    for t in s["top_pairs"]:
        print(f"  {t['src']} > {t['dst']}: {t['packets']}")
    if a.list:
        print("--- packets")
        for i, p in enumerate(pkts[:a.list]):
            print(describe(i, p))
    print("--- findings (unanswered inside this capture)" if findings else "--- no findings")
    for f in findings:
        where = f"#{f['packet']}" if f["packet"] is not None else "-"
        print(f"{f['rule']:<18} {where:<6} {f['detail']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
