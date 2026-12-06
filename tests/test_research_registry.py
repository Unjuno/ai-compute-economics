"""Research metadata and hash checks are stdlib-only and do not need network."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from src import research

class ResearchRegistryTests(unittest.TestCase):
    def test_path_rejects_escape(self):
        for path in ("../x","/tmp/x","x/../y","x//y","x\\y",""):
            with self.subTest(path=path),self.assertRaises(ValueError):
                research.safe_path(path)

    def test_detects_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"x";p.write_bytes(b"good")
            inv=[{"path":"x","bytes":4,"sha256":hashlib.sha256(b"good").hexdigest()}]
            self.assertEqual(research.verify_files(tmp,inv),[])
            p.write_bytes(b"bad")
            self.assertEqual(research.verify_files(tmp,inv),["MISMATCH x"])
            p.unlink()
            self.assertEqual(research.verify_files(tmp,inv),["MISSING x"])

    def test_frozen_inventory(self):
        # Legacy collection workflow tests don't mutate these paths.
        r=research.verify()
        self.assertEqual(r["status"],"PASS")
        self.assertGreaterEqual(r["active_checkpoint"],24)
