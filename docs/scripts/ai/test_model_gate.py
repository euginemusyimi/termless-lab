import hashlib, json, os, pickle, struct, tempfile, unittest
from model_gate import gate, scan_pickle_bytes, check_safetensors

class Evil:
    def __reduce__(self): return (os.system, ("echo not-run",))

def st_bytes(hdr, payload=b"\0" * 8):
    h = json.dumps(hdr).encode(); return struct.pack("<Q", len(h)) + h + payload

class GateTests(unittest.TestCase):
    def setUp(self): self.d = tempfile.mkdtemp()
    def put(self, name, data):
        p = os.path.join(self.d, name); open(p, "wb").write(data); return p, hashlib.sha256(data).hexdigest()
    def test_good_safetensors(self):
        p, h = self.put("m.safetensors", st_bytes({"w": {"dtype": "F32", "shape": [2], "data_offsets": [0, 8]}}))
        self.assertEqual(gate(p, {"m.safetensors": h}), (True, []))
    def test_hash_mismatch(self):
        p, h = self.put("m.safetensors", st_bytes({}))
        self.assertEqual(gate(p, {"m.safetensors": "0" * 64}), (False, ["hash mismatch"]))
    def test_not_in_manifest(self):
        p, _ = self.put("m.safetensors", st_bytes({})); self.assertFalse(gate(p, {})[0])
    def test_bad_offsets(self):
        p, h = self.put("m.safetensors", st_bytes({"w": {"data_offsets": [0, 999]}}))
        self.assertFalse(gate(p, {"m.safetensors": h})[0])
    def test_pickle_refused_by_default(self):
        p, h = self.put("m.pkl", pickle.dumps({"a": 1})); self.assertFalse(gate(p, {"m.pkl": h})[0])
    def test_pickle_with_os_system_found_without_running(self):
        data = pickle.dumps(Evil(), protocol=2)   # stream only; never loaded here
        self.assertTrue(any("os" in f or "posix" in f for f in scan_pickle_bytes(data)))
        p, h = self.put("m.pkl", data); self.assertFalse(gate(p, {"m.pkl": h}, allow_pickle=True)[0])
    def test_plain_pickle_passes_when_allowed(self):
        p, h = self.put("m.pkl", pickle.dumps({"a": [1, 2]}, protocol=2))
        self.assertEqual(gate(p, {"m.pkl": h}, allow_pickle=True), (True, []))
    def test_protocol4_stack_global(self):
        self.assertTrue(scan_pickle_bytes(pickle.dumps(Evil(), protocol=4)))
    def test_truncated_header(self):
        p, _ = self.put("t.safetensors", b"\x01\x02"); self.assertEqual(check_safetensors(p), ["file too short"])
    def test_unknown_format(self):
        p, h = self.put("m.gguf", b"GGUF"); self.assertEqual(gate(p, {"m.gguf": h}), (False, ["unknown format"]))

if __name__ == "__main__": unittest.main()
