#!/usr/bin/env python3
"""Gate for a downloaded model file, run BEFORE anything loads it. Standard library only.

Checks, in order (first failure stops):
  1. SHA-256 of the file must equal the hash in my own manifest (a JSON file: {"file name": "sha256"}).
     The hash comes from a source I trust separately from the download.
  2. A pickle-based file (.pkl .pickle .pt .pth .bin that starts like a pickle or a zip holding one)
     is refused unless it is explicitly allowed. For a pickle stream, pickletools lists opcodes without
     running anything; imports of dangerous modules (os, subprocess, builtins eval/exec, socket...) fail.
  3. A .safetensors file must have a sane header: 8-byte length, JSON object, offsets inside the file.
Limits: this does NOT detect weight-level backdoors in the model's behaviour; no static check can.
A pickle scan can be evaded, so the safe path is to prefer safetensors and refuse pickle outright.
Signature verification (OpenSSF model signing / Sigstore) is the stronger control and is not done here.
"""
import hashlib
import json
import pickletools
import struct
import sys
import zipfile

DANGEROUS = {"os", "posix", "nt", "subprocess", "sys", "socket", "builtins", "shutil", "runpy",
             "importlib", "ctypes", "pty", "commands", "webbrowser", "requests", "urllib"}
PICKLE_EXT = (".pkl", ".pickle", ".pt", ".pth", ".bin", ".ckpt")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def scan_pickle_bytes(data):
    """Return list of findings for one pickle stream (never unpickles)."""
    out, strings = [], []
    try:
        for op, arg, _ in pickletools.genops(data):
            if op.name in ("SHORT_BINUNICODE", "BINUNICODE", "UNICODE", "STRING", "BINSTRING", "SHORT_BINSTRING"):
                strings.append(arg)
            if op.name == "GLOBAL" and isinstance(arg, str):
                mod = arg.split(" ")[0]
                if mod.split(".")[0] in DANGEROUS:
                    out.append(f"imports {arg.replace(' ', '.')}")
            elif op.name == "STACK_GLOBAL" and len(strings) >= 2:
                mod, name = strings[-2], strings[-1]
                if str(mod).split(".")[0] in DANGEROUS:
                    out.append(f"imports {mod}.{name}")
    except Exception as e:
        out.append(f"unparseable pickle stream: {e.__class__.__name__}")
    return out


def check_safetensors(path):
    with open(path, "rb") as f:
        raw = f.read(8)
        if len(raw) < 8:
            return ["file too short"]
        (n,) = struct.unpack("<Q", raw)
        size = f.seek(0, 2)
        if n > size - 8 or n > 100_000_000:
            return ["header length larger than file"]
        f.seek(8)
        try:
            hdr = json.loads(f.read(n))
        except Exception:
            return ["header is not JSON"]
    if not isinstance(hdr, dict):
        return ["header is not an object"]
    problems = []
    data_len = size - 8 - n
    for k, v in hdr.items():
        if k == "__metadata__":
            continue
        try:
            a, b = v["data_offsets"]
            if not (0 <= a <= b <= data_len):
                problems.append(f"tensor {k}: offsets outside file")
        except Exception:
            problems.append(f"tensor {k}: bad entry")
    return problems


def gate(path, manifest, allow_pickle=False):
    """Return (ok, [reasons])."""
    name = path.replace("\\", "/").rsplit("/", 1)[-1]
    want = manifest.get(name)
    if not want:
        return False, [f"{name} not in manifest"]
    if sha256_file(path) != want.lower():
        return False, ["hash mismatch"]
    low = name.lower()
    if low.endswith(".safetensors"):
        p = check_safetensors(path)
        return (not p), p
    if low.endswith(PICKLE_EXT):
        if not allow_pickle:
            return False, ["pickle-based format refused (use safetensors, or allow explicitly)"]
        with open(path, "rb") as f:
            head = f.read(4)
        found = []
        if head[:2] == b"PK":
            with zipfile.ZipFile(path) as z:
                for n in z.namelist():
                    if n.endswith(".pkl"):
                        found += scan_pickle_bytes(z.read(n))
        else:
            with open(path, "rb") as f:
                found = scan_pickle_bytes(f.read())
        return (not found), found
    return False, ["unknown format"]


if __name__ == "__main__":
    # Usage: model_gate.py manifest.json file [--allow-pickle]
    mf = json.load(open(sys.argv[1]))
    ok, why = gate(sys.argv[2], mf, "--allow-pickle" in sys.argv)
    print("PASS" if ok else "FAIL", "; ".join(why))
    sys.exit(0 if ok else 2)
