"""Exercise Jo boot mastering against a real SDK codec and temporary CD root."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

BOOT = Path(__file__).resolve().parents[1]
CODEC = BOOT.parents[1] / "cd_environment/sdk/joengine-2026.7/Compiler/COMMON/jo_lz.py"
HELPER = BOOT / "console/boot_program.py"
RAW = (b"TWC98\x00" * 31 + b"final-patch!") + bytes(range(64)) * 2


class BootProgramTransport(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name)
        cd = self.project / "cd"
        cd.mkdir()
        self.source = cd / "PROGRAM.BIN"
        self.source.write_bytes(RAW)
        self.packed = cd / "BOOTPG.BIN"
        self.header = self.project / "payload_generated.h"
        self.header.write_text("#define TWC_PROGRAM_BYTES 326u\n#define TWC_PROGRAM_FNV 0x4b33444eu\n")
        self.manifest = self.project / "payload_manifest.json"
        self.prepared = {"copied_bytes": 326, "program_fnv1a32": "4b33444e",
                         "program_sha256": "def4b5736f959e4a2ebcf8c30723aee9dd0e9d81e92f15242b185ad1c9b62352",
                         "resources": [], "expected_iso_file_count": 7, "console_mode_enabled": True}
        self.manifest.write_text(json.dumps(self.prepared))

    def master(self, enabled=True, codec=CODEC):
        self.assertTrue(HELPER.is_file(), "Bootstrap mastering must emit the verified transport")
        return subprocess.run([sys.executable, str(HELPER), "--project", str(self.project),
                               "--codec", str(codec), *(["--jolz"] if enabled else [])],
                              capture_output=True, text=True)

    def test_auxiliary_round_trip_and_prepared_identity(self):
        for _ in range(2):
            result = self.master()
            self.assertEqual(result.returncode, 0, result.stderr)
        data = self.packed.read_bytes()
        self.assertEqual(self.source.read_bytes(), RAW)
        self.assertEqual(data[:8], b"JOLZ\x00\x00\x01F")
        self.assertEqual(runpy.run_path(str(CODEC))["decompress"](data[4:]), RAW)
        manifest = json.loads(self.manifest.read_text())
        self.assertEqual(manifest["expected_iso_file_count"], 8)
        entry = manifest["boot_program_transport"]
        self.assertEqual((entry["logical_name"], entry["logical_bytes"], entry["logical_sha256"],
                          entry["logical_fnv1a32"]), ("PROGRAM.BIN", 326, self.prepared["program_sha256"], "4b33444e"))
        self.assertEqual((entry["stored_name"], entry["stored_bytes"], entry["stored_sha256"]),
                         ("BOOTPG.BIN", len(data), hashlib.sha256(data).hexdigest()))

    def test_raw_after_jolz_restores_clean_inventory_and_header(self):
        raw_header = self.header.read_bytes()
        self.assertEqual(self.master().returncode, 0)
        self.assertNotEqual(self.header.read_bytes(), raw_header)
        result = self.master(enabled=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.packed.exists())
        self.assertEqual(self.header.read_bytes(), raw_header)
        self.assertEqual(json.loads(self.manifest.read_text()), self.prepared)
        self.assertEqual(self.source.read_bytes(), RAW)

    def test_interrupted_auxiliary_cannot_enter_raw_or_repeated_packed_disc(self):
        unrelated = self.source.parent / "KEEP.DAT"
        unrelated.write_bytes(b"original resource")
        for enabled in (False, True, True, False):
            with self.subTest(enabled=enabled):
                (self.source.parent / "BOOTPG.BIN.tmp").write_bytes(b"incomplete")
                result = self.master(enabled=enabled)
                self.assertEqual(result.returncode, 0, result.stderr)
                names = {path.name for path in self.source.parent.iterdir()}
                self.assertEqual(names, {"PROGRAM.BIN", "KEEP.DAT"} | ({"BOOTPG.BIN"} if enabled else set()))
                self.assertEqual(unrelated.read_bytes(), b"original resource")

    def test_rejects_program_differing_from_prepared_identity(self):
        for key, value in (("program_fnv1a32", "00000000"), ("copied_bytes", 325), ("program_sha256", "0" * 64)):
            with self.subTest(key=key):
                self.manifest.write_text(json.dumps(dict(self.prepared, **{key: value})))
                result = self.master()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("identity", result.stderr.lower())
                self.assertFalse(self.packed.exists())

    def test_bad_encoder_output_cannot_publish_transport(self):
        # Fault injection at the codec boundary. Keep the supplied decoder real.
        for suffix in ("return data[:-1]", "return data[:7] + b'X' + data[8:]",
                       "return b'BAD!' + data[4:]", "return data[:9] + b'X' + data[10:]"):
            with self.subTest(fault=suffix):
                codec = self.project / "damaged_codec.py"
                codec.write_text(CODEC.read_text() + "\noriginal = compress_file\n"
                                 + "def compress_file(raw):\n    data = original(raw)\n    " + suffix + "\n")
                before = self.manifest.read_bytes(), self.header.read_bytes()
                result = self.master(codec=codec)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.packed.exists())
                self.assertEqual((self.manifest.read_bytes(), self.header.read_bytes()), before)


if __name__ == "__main__":
    unittest.main()
