"""The three retired FS bodies have a complete, bounded source contract."""
import copy
import importlib.util
import json
from pathlib import Path
import unittest

BOOT = Path(__file__).resolve().parents[1]
ROOT = BOOT.parents[1]


class FsCaveContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("fs_caves", BOOT / "console/audit_fs_caves.py")
        cls.audit = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.audit)
        cls.epr = (ROOT / "intake_r02/recovered/epr20819.24").read_bytes()
        cls.contract = json.loads((BOOT / "console/contracts/fs_caves.json").read_text())

    def test_exact_tails_keep_all_three_entry_stubs_and_next_live_function(self):
        report = self.audit.audit_fs_caves(self.epr)
        self.assertEqual(report["total_bytes"], 588)
        self.assertEqual([(r["start_raw"], r["end_raw"]) for r in report["caves"]],
                         [(0x9620, 0x96bc), (0x96c8, 0x9764), (0x9770, 0x9884)])
        self.assertEqual(report["retained_entry_prefix_bytes"], 12)
        self.assertEqual(report["external_candidates_classified"], 8)
        self.assertEqual(report["upper_clone_pointers_retired_by_BSS"], 14)
        self.assertEqual(report["original_helper_callers_retired"], [0x96f4, 0x979c])

    def test_missing_guard_or_missing_entry_requirement_is_rejected(self):
        for key in ("guards", "required_prepared_entries", "literal_pool_classification"):
            contract = copy.deepcopy(self.contract)
            contract[key].pop()
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "contract|inventory|classification"):
                self.audit.audit_fs_caves(self.epr, contract)

    def test_changed_live_reference_or_expanded_cave_is_rejected(self):
        for offset in (0x94d2, 0x95da, 0x96f4, 0x9770, 0xe57e8):
            epr = bytearray(self.epr)
            epr[offset] ^= 1
            with self.subTest(offset=hex(offset)), self.assertRaises(ValueError):
                self.audit.audit_fs_caves(bytes(epr))
        contract = copy.deepcopy(self.contract)
        contract["caves"][-1]["end_raw"] += 2
        with self.assertRaisesRegex(ValueError, "reservation"):
            self.audit.audit_fs_caves(self.epr, contract)

    def test_reference_inventory_cannot_silently_drop_an_external_candidate(self):
        contract = copy.deepcopy(self.contract)
        contract["instruction_references"] = [r for r in contract["instruction_references"]
                                                if r["raw_offset"] != 0x95da]
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.audit.audit_fs_caves(self.epr, contract)


if __name__ == "__main__":
    unittest.main()
