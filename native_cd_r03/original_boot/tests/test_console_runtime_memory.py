"""The persistent runtime is bounded by original allocators, not blank RAM."""
import copy
import importlib.util
from pathlib import Path
import unittest

BOOT = Path(__file__).resolve().parents[1]
ROOT = BOOT.parents[1]


class RuntimeMemoryContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location(
            "runtime_memory_audit", BOOT / "console/audit_runtime_memory.py")
        cls.audit = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.audit)
        cls.epr = (ROOT / "intake_r02/recovered/epr20819.24").read_bytes()

    def test_original_allocator_bounds_leave_exact_reservations(self):
        report = self.audit.audit_runtime_memory(self.epr)
        self.assertEqual(report["acct"]["bytes"], 26184)
        self.assertEqual(report["acct"]["end"], 0x002f6648)
        self.assertEqual(report["runtime_span"], [0x002f6648, 0x002f7000])
        self.assertEqual(report["capa_span"], [0x002f7000, 0x002ff000])
        self.assertEqual(report["scratch_span"], [0x002ff000, 0x002ff800])
        self.assertEqual(report["carrier_raw_span"], [0xfa000, 0xfa9b8])

    def test_live_original_palette_prevents_reusing_upper_transfer_half(self):
        report = self.audit.audit_runtime_memory(self.epr)
        self.assertEqual(report["palette_pointer_offsets"], [0x3b6dc, 0x3ce4c])
        self.assertEqual(report["palette_span_start"], 0x002ff800)
        contract = copy.deepcopy(self.audit.load_contract())
        contract["scratch_span"][1] = 0x00300000
        with self.assertRaisesRegex(ValueError, "reservation"):
            self.audit.audit_runtime_memory(self.epr, contract)

    def test_runtime_cannot_expand_into_capa(self):
        contract = copy.deepcopy(self.audit.load_contract())
        contract["runtime_span"][1] += 4
        with self.assertRaisesRegex(ValueError, "reservation"):
            self.audit.audit_runtime_memory(self.epr, contract)

    def test_changed_allocator_or_nonblank_carrier_is_rejected(self):
        for offset in (0x3ff12, 0x40018, 0x400b4, 0x3ce4c, 0xfa000):
            modified = bytearray(self.epr)
            modified[offset] ^= 1
            with self.subTest(offset=hex(offset)), self.assertRaises(ValueError):
                self.audit.audit_runtime_memory(bytes(modified))


if __name__ == "__main__":
    unittest.main()
