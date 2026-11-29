"""Black-box checks against the user's verified EPR and incomplete archive."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
TOOL = ROOT / "tools/prepare_payloads.py"
EPR = Path(os.environ.get("TWC98_EPR", WORKSPACE / "research_hw/recovered/epr20819.24"))
ARCHIVE = Path(os.environ.get("TWC98_ZIP", WORKSPACE / "project_sources/06-twcup98.zip"))
EXPECTED = {
    "MATINIT.BIN": (156, "00f33f08523a487a4ef4b03d4e84500452c18d23ba6824e8ffe82fb8da55617a"),
    "FLAGSET.BIN": (26, "e321c0d89319c62d7580b3a535a592183761f374af54ca8b769246e385169cf7"),
}


class PayloadPreparation(unittest.TestCase):
    def invoke(self, source, directory):
        output = Path(directory) / "cd"
        manifest = Path(directory) / "payloads.json"
        result = subprocess.run(
            [sys.executable, str(TOOL), str(source), "--output", str(output),
             "--manifest", str(manifest)], capture_output=True, text=True)
        return result, output, manifest

    def check_payloads(self, source):
        with tempfile.TemporaryDirectory() as tmp:
            result, output, manifest = self.invoke(source, tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual({p.name for p in output.iterdir()}, set(EXPECTED))
            for name, (size, digest) in EXPECTED.items():
                data = (output / name).read_bytes()
                self.assertEqual(len(data), size)
                self.assertEqual(hashlib.sha256(data).hexdigest(), digest)
            record = json.loads(manifest.read_text())
            self.assertEqual(record["source_chip"]["name"], "epr20819.24")
            self.assertEqual(record["source_chip"]["sha1"],
                             "f66cc955181720661a0334fe67fa5750ddf9758b")
            self.assertEqual(record["verified_scope"], "program_chip_and_two_helpers_only")
            self.assertIs(record["full_game_verified"], False)

    @unittest.skipUnless(EPR.is_file(), "set TWC98_EPR to verified epr20819.24")
    def test_verified_program_produces_exact_native_code(self):
        self.check_payloads(EPR)

    @unittest.skipUnless(ARCHIVE.is_file(), "set TWC98_ZIP to the supplied archive")
    def test_complete_program_is_recoverable_from_truncated_zip(self):
        self.check_payloads(ARCHIVE)

    @unittest.skipUnless(EPR.is_file(), "set TWC98_EPR to verified epr20819.24")
    def test_changed_program_does_not_create_payloads(self):
        data = bytearray(EPR.read_bytes())
        data[0x5a670] ^= 1
        self.assert_rejected(bytes(data), "identity")

    @unittest.skipUnless(EPR.is_file(), "set TWC98_EPR to verified epr20819.24")
    def test_incomplete_program_does_not_create_payloads(self):
        self.assert_rejected(EPR.read_bytes()[:-1], "size")

    @unittest.skipUnless(ARCHIVE.is_file(), "set TWC98_ZIP to the supplied archive")
    def test_incomplete_program_zip_record_is_rejected(self):
        self.assert_rejected(ARCHIVE.read_bytes()[:1000], "incomplete")

    def assert_rejected(self, data, expected_message):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "bad_input.bin"
            source.write_bytes(data)
            result, output, manifest = self.invoke(source, tmp)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(expected_message, result.stderr.lower())
            self.assertFalse(output.exists())
            self.assertFalse(manifest.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
