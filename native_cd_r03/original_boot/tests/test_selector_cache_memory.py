"""Check the scoped ownership proof and reject real allocation escapes."""
from pathlib import Path
import copy
import importlib.util
import struct
import unittest

ROOT = Path(__file__).resolve().parents[3]
CONSOLE = ROOT / "native_cd_r03/original_boot/console"
spec = importlib.util.spec_from_file_location("selector_memory", CONSOLE / "audit_selector_memory.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class SelectorMemoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        epr = ROOT / "intake_r02/recovered/epr20819.24"
        cls.assets = ROOT / "native_cd_r03/assets/filesystem"
        if not epr.exists() or not (cls.assets / "MOTION.DAT").exists():
            raise unittest.SkipTest("Verified original resources are required")
        cls.epr = epr.read_bytes()

    def test_original_resources_and_guarded_importers_fit(self):
        result = audit.audit_selector_memory(self.epr, self.assets)
        self.assertTrue(result["passed"])
        self.assertEqual(result["cached_bytes"], 167004)
        self.assertEqual(result["slots"][-1][1], 0x002e8c5c)
        self.assertEqual(len(result["kits"]), 38)
        self.assertEqual(result["motion"]["maximum_stream_end"], 0x002857f0)
        self.assertEqual(result["cup_model"]["end"], 0x002a9718)

    def test_gate_or_reservation_change_needs_new_proof(self):
        for key in ("reservation", "metadata", "gate"):
            with self.subTest(key=key):
                contract = copy.deepcopy(audit.load_contract())
                if key == "gate":
                    contract[key]["saved_pr"] = [0x060089c4]
                else:
                    contract[key][0] -= 4
                with self.assertRaisesRegex(ValueError, "reservation or lifetime"):
                    audit.audit_selector_memory(self.epr, self.assets, contract)

    def test_motion_indirect_pointer_and_frame_count_cannot_escape(self):
        original = (self.assets / "MOTION.DAT").read_bytes()
        table = audit.u32(original, 8) - 0x00200000
        first = audit.u32(original, table) - 0x00200000
        for mutation in ("pointer", "count"):
            with self.subTest(mutation=mutation):
                data = bytearray(original)
                if mutation == "pointer":
                    struct.pack_into(">I", data, table, 0x002c0000)
                else:
                    struct.pack_into(">H", data, first, 65535)
                with self.assertRaisesRegex(ValueError, "Motion frame"):
                    audit.motion_layout(data)

    def test_texture_descriptor_cannot_read_past_kit(self):
        data = bytearray((self.assets / "TEXTM0.DAT").read_bytes())
        struct.pack_into(">H", data, 12 + 3 * 32 + 4, 65535)
        with self.assertRaises(ValueError):
            audit.texture_layout(data, True)

    def test_cup_model_pointer_cannot_escape(self):
        data = bytearray((self.assets / "POL_CUP.DAT").read_bytes())
        descriptor = audit.u32(data, 8) - 0x002a8000
        struct.pack_into(">I", data, descriptor, 0x002c0000)
        with self.assertRaisesRegex(ValueError, "Cup model arrays"):
            audit.cup_model_layout(data)


if __name__ == "__main__":
    unittest.main()
