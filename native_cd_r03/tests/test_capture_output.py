"""Host fixtures for read-only evidence destinations and input evidence scope."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


NATIVE = Path(__file__).resolve().parents[1]
ACTION = NATIVE / "original_boot/action_edges"
CAPTURES = ("run35_right_load", "run36_a_pending", "run37_a_delivery",
            "run38_b_pending", "run39_b_delivery", "run40_c_pending", "run41_c_delivery")


def tree(path):
    """Observe filesystem effects, including created empty directories."""
    result = {}
    for entry in sorted(path.rglob("*")):
        key = str(entry.relative_to(path))
        if entry.is_symlink():
            result[key] = ("symlink", str(entry.readlink()))
        elif entry.is_dir():
            result[key] = ("directory",)
        else:
            result[key] = ("file", entry.read_bytes())
    return result


class CaptureDestinationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.evidence = self.root / "evidence"
        for name in CAPTURES:
            self.capture(name)
        self.driver = self.root / "driver"
        self.driver.mkdir()
        (self.driver / "test_cd_delivery.py").write_bytes((ACTION / "test_cd_delivery.py").read_bytes())
        # The verifier is an external boundary here. A real child process writes
        # controlled result JSON; only the runner's filesystem effects are tested.
        (self.driver / "verify_cd_delivery.py").write_text(
            "import argparse,json\nfrom pathlib import Path\n"
            "p=argparse.ArgumentParser();p.add_argument('--output',type=Path)\n"
            "a,_=p.parse_known_args();a.output.write_text(json.dumps({'passed':True,'checks':[]}))\n")

    def capture(self, name):
        path = self.evidence / name
        (path / "emulator_state").mkdir(parents=True)
        (path / "run.json").write_text('{"fixture":true}\n')
        (path / "emulator_state/unchanged.mca").write_bytes(b"not an emulator state; preservation sentinel")
        return path

    def run_runner(self, output):
        return subprocess.run([sys.executable, str(self.driver / "test_cd_delivery.py"),
                               "--evidence", str(self.evidence), "--boot", str(self.root / "unused-boot"),
                               "--epr", str(self.root / "unused-epr"), "--output-dir", str(output)],
                              capture_output=True, text=True)

    def assert_rejected_unchanged(self, output, extra_root=None):
        before = tree(self.evidence)
        extra_before = tree(extra_root) if extra_root is not None else None
        result = self.run_runner(output)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(tree(self.evidence), before, "Rejected output must not create, delete or rewrite capture data")
        if extra_root is not None:
            self.assertEqual(tree(extra_root), extra_before)

    def test_later_case_capture_is_protected_before_first_case_writes(self):
        output = self.evidence / "run40_c_pending"
        (output / "A.json").write_text("previous evidence must not be unlinked")
        (output / "verification.json").write_text("previous summary must not be overwritten")
        self.assert_rejected_unchanged(output)

    def test_observed_capture_outside_case_table_is_protected(self):
        output = self.capture("another_observed_capture")
        (output / "verification.json").write_text("previous summary must not be overwritten")
        self.assert_rejected_unchanged(output)

    def test_new_subdirectory_of_later_capture_is_not_even_created(self):
        self.assert_rejected_unchanged(self.evidence / "run40_c_pending/new/reports")

    def test_new_subdirectory_of_other_observed_capture_is_not_created(self):
        output = self.capture("not_in_case_table") / "new/reports"
        self.assert_rejected_unchanged(output)

    def test_symlink_destination_into_capture_is_resolved_before_creation(self):
        alias = self.root / "alias"
        alias.symlink_to(self.evidence / "run40_c_pending", target_is_directory=True)
        self.assert_rejected_unchanged(alias / "new/reports")

    def test_observed_capture_reached_through_evidence_symlink_is_protected(self):
        external = self.root / "external_capture"
        (external / "emulator_state").mkdir(parents=True)
        (external / "run.json").write_text('{"fixture":true}\n')
        (self.evidence / "external_alias").symlink_to(external, target_is_directory=True)
        self.assert_rejected_unchanged(external / "new/reports", extra_root=external)

    def test_existing_output_directory_is_rejected_without_overwriting_summary(self):
        output = self.root / "existing_reports"
        output.mkdir()
        (output / "verification.json").write_text("earlier results")
        self.assert_rejected_unchanged(output, extra_root=output)

    def test_new_output_directory_outside_captures_can_receive_reports(self):
        output = self.evidence / "new_test_reports"
        original = {name: tree(self.evidence / name) for name in CAPTURES}
        self.run_runner(output)
        self.assertTrue((output / "verification.json").is_file())
        self.assertTrue((output / "A.json").is_file())
        self.assertEqual({name: tree(self.evidence / name) for name in CAPTURES}, original)


def input_snapshots(raw="ffcf"):
    port = {"serialized_raw_hex": raw,
            "serialized_little_endian_unsigned": int.from_bytes(bytes.fromhex(raw), "little")}
    sample = {"frame": {"raw_p1": 0xffff, "raw_p2": 0xffff},
              "physical_gamepad_serialization": {"port0": copy.deepcopy(port), "port1": copy.deepcopy(port)},
              "sgl_players": [{"current_active_low": 0xffff, "press_active_low": 0xffff} for _ in range(2)],
              "private_players": [{"current": 0, "pressed": 0} for _ in range(2)],
              "native_logical_ports": [0] * 6}
    return [copy.deepcopy(sample) for _ in range(3)]


class InputEvidenceScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("delivery_scope_tests", ACTION / "verify_cd_delivery.py")
        cls.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)

    def evidence(self, samples):
        helper = getattr(self.module, "input_release_evidence", None)
        self.assertIsNotNone(helper, "A scoped input evidence result is required")
        return helper(samples)

    def test_both_peripheral_ports_are_required_in_every_snapshot(self):
        for index in range(3):
            for port in ("port0", "port1"):
                with self.subTest(snapshot=index, missing=port):
                    samples = input_snapshots()
                    del samples[index]["physical_gamepad_serialization"][port]
                    evidence = self.evidence(samples)
                    self.assertFalse(evidence["passed"])
                    self.assertFalse(evidence["both_peripheral_ports_observed"])

    def test_equal_non_neutral_peripheral_values_do_not_assert_physical_neutrality(self):
        # The previously observed held-direction serialization is deliberately
        # unchanged. Equality must not turn into a physical-neutral verdict.
        evidence = self.evidence(input_snapshots("7fcf"))
        self.assertTrue(evidence["native_private_sgl_neutral"])
        self.assertTrue(evidence["peripheral_serializations_equal"])
        self.assertIsNone(evidence["peripheral_neutral"])

    def test_native_held_input_fails_even_when_peripheral_serializations_match(self):
        samples = input_snapshots()
        samples[1]["frame"]["raw_p1"] = 0xfffe
        evidence = self.evidence(samples)
        self.assertFalse(evidence["passed"])
        self.assertFalse(evidence["native_private_sgl_neutral"])

    def test_changed_peripheral_serialization_fails_the_equality_gate(self):
        samples = input_snapshots()
        samples[1]["physical_gamepad_serialization"]["port0"] = input_snapshots("7fcf")[0]["physical_gamepad_serialization"]["port0"]
        evidence = self.evidence(samples)
        self.assertFalse(evidence["passed"])
        self.assertFalse(evidence["peripheral_serializations_equal"])


if __name__ == "__main__":
    unittest.main()
