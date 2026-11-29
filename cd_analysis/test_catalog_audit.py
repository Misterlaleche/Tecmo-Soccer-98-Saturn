"""Integration checks against verified user input, not synthetic replacement data.

Run from bundle root: python -m unittest discover -s cd_analysis -p 'test_*.py'
"""
from pathlib import Path
import json
import unittest
from unittest.mock import patch

import catalog_audit as audit


class CatalogEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((audit.BASE / "research_hw/manifest.json").read_text())
        cls.image = audit.VerifiedImage(audit.BASE / "research_hw/recovered", cls.manifest)
        cls.catalog = audit.catalog(cls.image, cls.manifest)
        cls.entries = {e["name"]: e for e in cls.catalog["entries"]}

    def test_input_hashes_gate_analysis(self):
        original = audit.hashes
        def incorrect_hash(data):
            h = original(data)
            h["sha1"] = "0" * 40
            return h
        with patch.object(audit, "hashes", incorrect_hash):
            with self.assertRaisesRegex(ValueError, "Manifest mismatch"):
                audit.VerifiedImage(audit.BASE / "research_hw/recovered", self.manifest)

    def test_directory_signature_geometry_and_terminal_boundary(self):
        self.assertEqual(self.image.read(0,16), b"Run & Shoot   \x00\xeb")
        self.assertEqual(len(self.catalog["entries"]), 235)
        self.assertEqual(self.catalog["directory"]["table_end_exclusive"], 0xec0)
        self.assertEqual(self.catalog["entries"][0]["fs_start"], 0xec0)
        self.assertEqual(len(self.entries), 235)
        dummy = self.entries["DUMMY.DAT"]
        self.assertEqual(dummy["fs_start"], 0xe520c8)
        self.assertIsNone(dummy["fs_end_exclusive"])
        self.assertIsNone(dummy["directory_span_bytes"])

    def test_incomplete_asset_is_not_padded_or_hashed_as_complete(self):
        if audit.CHIPS[3] in self.image.raw:
            self.skipTest("Fourth chip now present: original partial-input check no longer applies")
        self.assertEqual(self.catalog["summary"], {"verified_complete":198, "partially_available":1, "missing":35, "terminal_unsized":1})
        asset = self.entries["CEL_EN01.DAT"]
        self.assertEqual((asset["fs_start"], asset["fs_end_exclusive"]), (0xbf7724, 0xc0358c))
        self.assertEqual((asset["directory_span_bytes"], asset["available_bytes"]), (48744,35036))
        self.assertIsNone(asset["cpu_order_sha256"])
        with self.assertRaisesRegex(ValueError, "unavailable ROM"):
            self.image.read(asset["fs_start"], asset["fs_end_exclusive"])
        self.assertEqual(self.entries["FBI.DAT"]["available_bytes"], 0)

    def test_native_output_count_instructions(self):
        p = self.image.program
        self.assertEqual(p[0x9816:0x9820].hex(), "64f227c034e822514409")
        self.assertEqual(p[0x9834:0x983e].hex(), "636235422d328ffa7d04")
        self.assertEqual(p[0x9850:0x9852].hex(), "1212")
        self.assertEqual(int.from_bytes(p[0x9880:0x9884], "big"), 0x24fffffc)

    def test_protected_targets_have_verified_prefixes_and_exact_transaction(self):
        expected = {
            "TECMO.DAT": (0x921390,0x92f224,532,56448,0x690ad2),
            "TITLE_S.BIN": (0x92f224,0x97c444,544,315392,0x697a22),
            "TITLE_W.BIN": (0x97c444,0x9c9664,544,315392,0x6be332),
        }
        for t in self.catalog["known_protected_transactions"]:
            self.assertEqual((t["fs_start"],t["fs_end_exclusive"],t["clear_prefix_bytes"],t["requested_output_bytes"],t["source_word_address"]), expected[t["name"]])
            self.assertEqual(t["clear_prefix_bytes"] + t["requested_output_bytes"], t["directory_span_bytes"])
            self.assertEqual(t["requested_output_bytes"] % 4, 0)
            self.assertIsNone(t["source_words_consumed"])
            self.assertFalse(t["decoder_executed"])

    def test_native_callers_and_filenames_match_program(self):
        p = self.image.program
        for name, call in (audit.PROTECTED | audit.ORDINARY).items():
            pos = call["filename_pc"] - audit.PROGRAM_RAM_BASE
            self.assertEqual(p[pos:pos+len(name)+1], name.encode("ascii") + b"\0")
        self.assertEqual(p[0x512c:0x512e].hex(), "430b")
        self.assertEqual(p[0x51f4:0x51f6].hex(), "430b")
        self.assertEqual(p[0x5236:0x5238].hex(), "430b")
        self.assertEqual(p[0x989e:0x98a0].hex(), "bf0d")


if __name__ == "__main__":
    unittest.main()
