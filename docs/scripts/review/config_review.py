#!/usr/bin/env python3
"""Heuristic review of cloud configs exported as JSON. Reads files only; changes nothing.

Detects:
  AWS IAM / bucket policy : Allow with Action "*" or "svc:*"; Resource "*" with a sensitive action;
                            Principal "*" with no Condition; iam:PassRole on "*"
  AWS security group      : ingress from 0.0.0.0/0 or ::/0 on SSH (22), RDP (3389) or all ports
  Azure NSG rules         : inbound Allow from *, Internet, or 0.0.0.0/0 to SSH, RDP or all ports
Input shapes: an IAM/bucket policy document; `aws ec2 describe-security-groups` output;
              `az network nsg rule list -o json` output (a list of rules).
This is a first-pass checker. It misses things (conditions, SCPs, NACLs, peering) and can flag
intentional rules, so every finding still needs a person to read it in context.
Usage: python3 config_review.py file1.json [file2.json ...]   (exit 1 if any high finding)
"""
import json
import sys

SENSITIVE = ("iam:*", "s3:*", "kms:*", "sts:assumerole", "ec2:*", "organizations:*", "secretsmanager:*", "lambda:*")
RISKY_PORTS = {"22": "SSH", "3389": "RDP"}
ANYWHERE = {"*", "0.0.0.0/0", "::/0", "internet", "any"}


def as_list(x):
    return x if isinstance(x, list) else ([] if x is None else [x])


def review_policy(doc, name):
    out = []
    for i, st in enumerate(as_list(doc.get("Statement"))):
        if st.get("Effect") != "Allow":
            continue
        sid = st.get("Sid", "statement-%d" % i)
        actions = [str(a) for a in as_list(st.get("Action"))]
        resources = [str(r) for r in as_list(st.get("Resource"))]
        if st.get("NotAction") is not None:
            out.append(("high", name, sid, "Allow with NotAction grants everything except the listed actions"))
        if "*" in actions or "*:*" in actions:
            out.append(("high", name, sid, "Allow Action \"*\" (full access)"))
        else:
            for a in actions:
                if a.endswith(":*"):
                    out.append(("medium", name, sid, "service-wide wildcard action %s" % a))
        if "*" in resources and any(a.lower() in SENSITIVE or a == "*" for a in actions):
            out.append(("high", name, sid, "sensitive action on Resource \"*\""))
        if any(a.lower() == "iam:passrole" for a in actions) and "*" in resources:
            out.append(("high", name, sid, "iam:PassRole on Resource \"*\" (privilege escalation path)"))
        princ = st.get("Principal")
        public = princ == "*" or (isinstance(princ, dict) and "*" in as_list(princ.get("AWS")))
        if public and not st.get("Condition"):
            out.append(("high", name, sid, "Principal \"*\" with no Condition (public access)"))
    return out


def review_sgs(doc, name):
    out = []
    for sg in doc.get("SecurityGroups", []):
        gid = sg.get("GroupId", "sg")
        for perm in sg.get("IpPermissions", []):
            cidrs = [r.get("CidrIp", "") for r in perm.get("IpRanges", [])] + [r.get("CidrIpv6", "") for r in perm.get("Ipv6Ranges", [])]
            if not any(c in ("0.0.0.0/0", "::/0") for c in cidrs):
                continue
            proto = perm.get("IpProtocol")
            lo, hi = perm.get("FromPort"), perm.get("ToPort")
            if proto == "-1":
                out.append(("high", name, gid, "all traffic allowed from anywhere"))
                continue
            for port, label in RISKY_PORTS.items():
                if lo is not None and hi is not None and int(lo) <= int(port) <= int(hi):
                    out.append(("high", name, gid, "%s (%s) open to the internet" % (label, port)))
    return out


def review_nsg(rules, name):
    out = []
    for r in rules:
        if r.get("direction") != "Inbound" or r.get("access") != "Allow":
            continue
        srcs = [str(s).lower() for s in (as_list(r.get("sourceAddressPrefix")) + as_list(r.get("sourceAddressPrefixes")))]
        if not any(s in ANYWHERE for s in srcs):
            continue
        ports = [str(p) for p in (as_list(r.get("destinationPortRange")) + as_list(r.get("destinationPortRanges")))]
        rid = r.get("name", "rule")
        for p in ports:
            if p in ("*", "0-65535"):
                out.append(("high", name, rid, "all ports allowed from anywhere"))
            else:
                lo, _, hi = p.partition("-")
                hi = hi or lo
                for port, label in RISKY_PORTS.items():
                    if lo.isdigit() and hi.isdigit() and int(lo) <= int(port) <= int(hi):
                        out.append(("high", name, rid, "%s (%s) open to the internet" % (label, port)))
    return out


def review_file(path):
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    if isinstance(doc, list):
        return review_nsg(doc, path)
    if "SecurityGroups" in doc:
        return review_sgs(doc, path)
    if "Statement" in doc:
        return review_policy(doc, path)
    if "PolicyDocument" in doc:
        return review_policy(doc["PolicyDocument"], path)
    return [("info", path, "-", "unrecognised shape; nothing checked")]


def main(argv):
    findings = []
    for p in argv:
        findings += review_file(p)
    for sev, name, ident, msg in findings:
        print("%-6s %s [%s] %s" % (sev.upper(), name, ident, msg))
    print("\n%d findings (%d high)" % (len(findings), sum(1 for f in findings if f[0] == "high")))
    return 1 if any(f[0] == "high" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
