"""Run real controls and real RTC/native688 C against scheduler/input boundaries."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest


CASES = (
    "inactive_start_joins", "pause_resume", "long_pause_and_resume_release",
    "p2_pause_cancel", "inactive_buttons_do_not_control_pause",
    "both_active_players_can_pause", "no_pause_during_selection", "return_from_menu",
    "join_selector_keeps_start_for_original", "retired_match_controller_cannot_pause",
    "pause_chord_from_other_pad", "same_pad_chord", "chord_does_not_cascade",
    "closes_only_open_intervals", "abort_restores_attract_and_clears_retired_prompt",
    "invalid_rtc_frame_is_untouched", "unexpected_bios_return_traps",
)


class ConsoleControlsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = shutil.which("cc")
        if not compiler:
            raise unittest.SkipTest("A host C compiler is required")
        cls.temporary = tempfile.TemporaryDirectory(prefix="twc-console-controls-")
        cls.binary = Path(cls.temporary.name) / "controls-test"
        cls.boot = Path(__file__).resolve().parents[1]
        subprocess.run([
            compiler, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
            "-DTWC_RTC_GUARD_HOST_TEST",
            str(cls.boot / "console/tests/test_controls.c"),
            str(cls.boot / "rtc/twc_rtc_guard.c"),
            str(cls.boot / "backup/twc_native_backup.c"),
            "-o", str(cls.binary),
        ], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_scheduler_input_clock_and_return_boundaries(self):
        for case in CASES:
            with self.subTest(case=case):
                result = subprocess.run([str(self.binary), case], capture_output=True,
                                        text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_all_original_preimages_when_source_is_available(self):
        repo = self.boot.parents[1]
        original = Path(os.environ.get("TWC_ORIGINAL_EPR", str(
            repo / "intake_r02/recovered/epr20819.24")))
        if not original.is_file():
            self.skipTest("Original World Cup EPR is not present; functional host tests still run")
        raw = original.read_bytes()
        contract = json.loads((self.boot / "console/contracts/control_hooks.json").read_text())
        self.assertEqual(hashlib.sha256(raw).hexdigest(), contract["source_epr_sha256"])
        checked = []

        def walk(value):
            if isinstance(value, dict):
                if "expected_hex" in value:
                    expected = bytes.fromhex(value["expected_hex"])
                    offset = int(value["address"], 16) - 0x06000000
                    self.assertEqual(len(expected), value["bytes"])
                    self.assertEqual(raw[offset:offset + len(expected)], expected, value["address"])
                    checked.append(value["address"])
                for child in value.values():
                    walk(child)
            elif isinstance(value, list):
                for child in value:
                    walk(child)

        walk(contract)
        self.assertEqual(len(checked), 38)
        lifetime = contract["match_controller_gate"]
        body = lifetime["controller_body"]
        begin = int(body["begin"], 16) - 0x06000000
        end = int(body["end_exclusive"], 16) - 0x06000000
        self.assertEqual(hashlib.sha256(raw[begin:end]).hexdigest(), body["sha256"])
        entry = int(lifetime["required_entry"], 16).to_bytes(4, "big")
        pointers = [offset for offset in range(0, len(raw) - 3, 2)
                    if raw[offset:offset + 4] == entry]
        self.assertEqual(pointers, [int(x, 16) for x in lifetime["all_entry_pointer_offsets"]])


if __name__ == "__main__":
    unittest.main()
