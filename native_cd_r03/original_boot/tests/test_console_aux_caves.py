"""New caves require the existing table/FS/credit retirements to be real."""
from pathlib import Path
import importlib.util
import json
import struct
import unittest

ROOT = Path(__file__).resolve().parents[3]
CONSOLE = ROOT / "native_cd_r03/original_boot/console"
spec = importlib.util.spec_from_file_location("aux_caves", CONSOLE / "audit_aux_caves.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class AuxCaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        original = ROOT / "intake_r02/recovered/epr20819.24"
        if not original.exists():
            raise unittest.SkipTest("Verified original EPR required")
        cls.epr = original.read_bytes()

    def prepared_model(self):
        prepared = bytearray(self.epr[0x4000:0xfc000])
        contract = json.loads((CONSOLE / "contracts/retired_aux_data.json").read_text())
        for row in contract["required_retired_entries"]:
            at = row["raw_offset"]
            prepared[at-0x4000:at-0x4000+12] = bytes.fromhex("d001402b0009000906000d00")
        prepared[0x8e88-0x4000:0x8e8c-0x4000] = bytes.fromhex("000b0009")
        for row in contract["required_credit_callers"]:
            at = row["raw_offset"]
            op = (0xb000 if row["kind"] == "BSR" else 0xa000) | (((0x8e88-at-4)//2) & 4095)
            struct.pack_into(">H", prepared, at-0x4000, op)
        for at in contract["required_poll_pointer_offsets"]:
            struct.pack_into(">I", prepared, at-0x4000, 0x06008e8c)
        prepared[0x582a-0x4000:0x5830-0x4000] = bytes.fromhex("000900090009")
        return prepared

    def test_exact_original_has_seven_separate_bounded_spans(self):
        result = audit.audit_aux_caves(self.epr)
        self.assertEqual(result["total_bytes"], 246)
        self.assertEqual([r["bytes"] for r in result["spans"]], [116, 16, 24, 24, 28, 10, 28])
        self.assertFalse(result["prepared_retirement_verified"])

    def test_unpatched_original_cannot_claim_retirement(self):
        with self.assertRaisesRegex(ValueError, "entry is still active"):
            audit.audit_aux_caves(self.epr, self.epr[0x4000:0xfc000])

    def test_one_live_copier_prevents_pool_reuse(self):
        # Synthetic preparation isolates the gate, not runtime execution.
        prepared = self.prepared_model()
        self.assertTrue(audit.audit_aux_caves(self.epr, prepared)["prepared_retirement_verified"])
        prepared[0x9aec-0x4000:0x9af8-0x4000] = self.epr[0x9aec:0x9af8]
        with self.assertRaisesRegex(ValueError, "twc_load_capa_table"):
            audit.audit_aux_caves(self.epr, prepared)

    def test_active_credit_entry_prevents_string_reuse(self):
        prepared = bytearray(self.epr[0x4000:0xfc000])
        for at in (0x96bc, 0x9764, 0x9ac8, 0x9aec):
            prepared[at-0x4000:at-0x4000+12] = bytes.fromhex("d001402b0009000906000d00")
        with self.assertRaisesRegex(ValueError, "credit renderers were not retired"):
            audit.audit_aux_caves(self.epr, prepared)

    def test_original_secondary_credit_caller_prevents_string_reuse(self):
        prepared = self.prepared_model()
        prepared[0x8bf8-0x4000:0x8bfa-0x4000] = self.epr[0x8bf8:0x8bfa]
        with self.assertRaisesRegex(ValueError, "credit caller remains active"):
            audit.audit_aux_caves(self.epr, prepared)

    def test_statistics_pool_requires_retired_original_caller(self):
        prepared = self.prepared_model()
        prepared[0x582a-0x4000:0x5830-0x4000] = self.epr[0x582a:0x5830]
        with self.assertRaisesRegex(ValueError, "Statistics caller must be NOP"):
            audit.audit_aux_caves(self.epr, prepared)

    def test_statistics_shared_literal_and_live_consumer_survive(self):
        for at in (0x6d78, 0x6d50):
            prepared = self.prepared_model()
            prepared[at-0x4000] ^= 1
            with self.assertRaisesRegex(ValueError, "Statistics shared literal or live consumer changed"):
                audit.audit_aux_caves(self.epr, prepared)

    def test_statistics_private_consumers_and_false_decodes_classified(self):
        result = audit.audit_aux_caves(self.epr)
        self.assertEqual(result["statistics_pool"]["false_instruction_offsets"], [0x6b06, 0x6c3e])
        self.assertEqual(result["statistics_pool"]["shared_literal_consumers"], [0x6c84, 0x6d50])
        self.assertEqual(result["statistics_pool"]["new_bytes"], 38)
        for row in result["spans"][-2:]:
            self.assertEqual(row["references"]["pointers"], [])
            self.assertFalse(row["start_raw"] <= 0x6d78 < row["end_raw"])


if __name__ == "__main__":
    unittest.main()
