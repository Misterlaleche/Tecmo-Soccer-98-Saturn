"""Behavioral fixtures for the versioned resident report, never game execution."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest


NATIVE = Path(__file__).resolve().parents[1]
ROOT = NATIVE.parent
sys.path.insert(0, str(NATIVE))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_fixture(directory, version=5, pending=0x04000200, phase=4):
    """Small synthetic build plus a real-format MCA; bytes are not game assets."""
    sizes = {1: 808, 2: 328, 3: 208, 4: 208, 5: 208}
    size = sizes[version]
    build, run = directory / "build", directory / "run"
    (build / "build").mkdir(parents=True)
    (run / "emulator_state").mkdir(parents=True)
    kernel = bytes(range(32))
    disc = b"synthetic inspector fixture; never executed"
    symbols = {
        "_twc_kernel_report": {"address": 0x06003000, "bytes": size},
        "_twc_native_frame_state": {"address": 0x06003400, "bytes": 48},
        "_twc_native_input_state": {"address": 0x06003450, "bytes": 88},
        "_twc_cd_status": {"address": 0x06003500, "bytes": 56},
        "_twc_native_backup_state": {"address": 0x06003600, "bytes": 552},
        "_twc_jamma_mmio_shadow": {"address": 0x06003540, "bytes": 12},
    }
    manifest = {"kernel_symbols": symbols, "kernel_sha256": sha(kernel),
                "program_fnv1a32": "00000000", "report_version": version,
                "report_bytes": size, "compact_diagnostics": version >= 3,
                "rtc_io_rebase_enabled": version >= 3,
                "native_input_enabled": version >= 3,
                "start_edge_latch_enabled": version >= 4,
                "action_edge_latch_enabled": version == 5,
                "pending_start_report_offset": 68 if version == 4 else None,
                "pending_action_report_offset": 68 if version == 5 else None,
                "patches": [{"raw_offset": 0x4000, "replacement_hex": "0009"}]}
    if version >= 4:
        symbols["_twc_pending_start_edges"] = {"address": 0x06003044, "bytes": 0}
        manifest["edge_profile"] = {
            "name": "actions" if version == 5 else "start", "report_version": version,
            "pending_mask": 0x0f000f00 if version == 5 else 0x30,
            "game_mask": 0x0f000f00 if version == 5 else 0x08000800,
            "pending_report_offset": 68,
            "private_press_addresses": [0x06003e0c, 0x06003e14] if version == 5 else [0x06003e2c],
        }
    high, low = bytearray(1048576), bytes(1048576)
    high[0xd00:0xd20] = kernel
    words = [0] * 42
    words[:4] = [0x54574b34, version, size, phase]
    words[16:18] = [7, pending]
    words[20], words[29] = 0x06004000, 9
    words[39:41] = [0x06003d00, 0x300]
    high[0x3000:0x3000 + 168] = struct.pack(">42I", *words)
    high[0x4000:0x4002] = b"\x00\x09"
    high[0x5e130:0x5e134] = struct.pack(">I", 0x06090000)
    high[0x90000] = high[0x90018] = 2
    high[0x90002:0x90008] = b"\xff" * 6
    high[0x9001a:0x90020] = b"\xff" * 6
    def section(name, entries):
        content = bytearray()
        for field, data in entries:
            field = field.encode("ascii")
            content += bytes([len(field)]) + field + struct.pack("<I", len(data)) + data
        return name.encode("ascii").ljust(32, b"\0") + struct.pack("<I", len(content)) + content
    def serialized(memory):
        result = bytearray(len(memory))
        result[0::2], result[1::2] = memory[1::2], memory[0::2]
        return bytes(result)
    data = bytearray(32)
    data[:8] = b"MDFNSVST"
    data += section("MAIN", [("WorkRAMH", serialized(high)), ("WorkRAML", serialized(low))])
    for cpu in ("SH2-M", "SH2-S"):
        data += section(cpu, [("PC", struct.pack("<I", 0x06004000)),
                              ("R", bytes(64)), ("CtrlRegs", bytes(12)), ("SysRegs", bytes(12))])
    struct.pack_into("<I", data, 20, len(data))
    state = run / "emulator_state/fixture.mca"
    state.write_bytes(data)
    receipt = {"exit_code": 0, "inputs_unchanged_during_run": True,
               "bios_sha256": "96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f",
               "argv": ["fixture", "-ss.cart", "none"],
               "autosaves": [{"sha256": sha(data)}],
               "input_images_before_run": [{"role": "CUE-referenced emulator input", "sha256": sha(disc)}]}
    (run / "run.json").write_text(json.dumps(receipt))
    (build / "build/kernel.bin").write_bytes(kernel)
    (build / "game.bin").write_bytes(disc)
    path = build / "payload_manifest.json"
    path.write_text(json.dumps(manifest))
    return {"build": build, "run": run, "state": state, "manifest": manifest,
            "manifest_path": path, "kernel": kernel, "raw": bytes(high[0x3000:0x3000 + size])}


class ReportInspectorFixtures(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)

    def cli(self, fixture, independent=False):
        if independent:
            argv = [NATIVE / "tools/inspect_original.py", fixture["run"], "--build-dir", fixture["build"]]
        else:
            argv = [NATIVE / "original_boot/inspect_state.py", fixture["state"],
                    "--manifest", fixture["manifest_path"]]
        return subprocess.run([sys.executable, *map(str, argv)], capture_output=True, text=True)

    def test_v5_mca_decodes_action_edges_and_rtc_without_labeling_them_start_bits(self):
        fixture = write_fixture(self.directory)
        result = self.cli(fixture)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)["report"]
        self.assertEqual(report["pending_action_edges"], 0x04000200)
        self.assertNotIn("pending_start_edges", report)
        self.assertEqual(report["rtc_rebases"], 7)
        independent = self.cli(fixture, independent=True)
        self.assertEqual(independent.returncode, 0, independent.stderr)
        output = json.loads((fixture["run"] / "independent_validation.json").read_text())
        self.assertEqual(output["extras"]["pending_action_edges"], 0x04000200)
        self.assertNotIn("pending_start_edges", output["extras"])

    def test_v4_report_with_v5_manifest_is_rejected_by_both_clis(self):
        fixture = write_fixture(self.directory, version=4, pending=0x10)
        fixture["manifest"]["report_version"] = 5
        fixture["manifest_path"].write_text(json.dumps(fixture["manifest"]))
        for independent in (False, True):
            with self.subTest(independent=independent):
                result = self.cli(fixture, independent)
                self.assertNotEqual(result.returncode, 0, result.stdout)

    def test_historical_v4_keeps_logical_start_bits(self):
        fixture = write_fixture(self.directory, version=4, pending=0x20)
        del fixture["manifest"]["edge_profile"]
        del fixture["manifest"]["action_edge_latch_enabled"]
        del fixture["manifest"]["pending_action_report_offset"]
        fixture["manifest_path"].write_text(json.dumps(fixture["manifest"]))
        result = self.cli(fixture)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)["report"]
        self.assertEqual(report["pending_start_edges"], 0x20)
        self.assertNotIn("pending_action_edges", report)

    def test_input_and_timing_readers_validate_and_label_v5(self):
        fixture = write_fixture(self.directory)
        path = load_module("fixture_input_path", NATIVE / "boot_analysis/input_injection/inspect_input_path.py")
        timing = load_module("fixture_timing", NATIVE / "boot_analysis/native_backup/timing_full_inspection/inspect_capture.py")
        sample = path.snapshot(fixture["run"], fixture["manifest"], fixture["kernel"])
        self.assertIn("pending_action_edges", sample)
        self.assertEqual(sample["pending_action_edges"], 0x04000200)
        self.assertIsNone(sample["pending_start_edges"])
        sample, _ = timing.read_capture(fixture["run"], fixture["manifest"], fixture["kernel"])
        self.assertIn("report_profile", sample)
        self.assertEqual(sample["report_profile"]["edge_profile"], "actions")

    def test_input_and_timing_readers_reject_a_mixed_manifest(self):
        fixture = write_fixture(self.directory, version=4, pending=0x10)
        fixture["manifest"]["report_version"] = 5
        path = load_module("fixture_input_reject", NATIVE / "boot_analysis/input_injection/inspect_input_path.py")
        timing = load_module("fixture_timing_reject", NATIVE / "boot_analysis/native_backup/timing_full_inspection/inspect_capture.py")
        for reader in (path.snapshot, timing.read_capture):
            with self.subTest(reader=reader.__name__), self.assertRaises(ValueError):
                reader(fixture["run"], fixture["manifest"], fixture["kernel"])

    def test_historical_layouts_and_file_record_counts_remain_readable(self):
        for version, records in ((1, 16), (2, 4), (3, 1), (4, 1), (5, 1)):
            with self.subTest(version=version):
                fixture = write_fixture(self.directory / str(version), version=version, pending=0)
                if version <= 2:
                    for key in ("report_version", "report_bytes", "compact_diagnostics",
                                "rtc_io_rebase_enabled", "start_edge_latch_enabled",
                                "action_edge_latch_enabled", "pending_start_report_offset",
                                "pending_action_report_offset"):
                        del fixture["manifest"][key]
                fixture["manifest_path"].write_text(json.dumps(fixture["manifest"]))
                result = self.cli(fixture)
                self.assertEqual(result.returncode, 0, result.stderr)
                output = json.loads(result.stdout)
                self.assertEqual(len(output["report"]["files"]), records)
                self.assertEqual("rtc_rebases" in output["report"], version >= 3)

    def test_terminal_registers_are_never_pending_or_rtc_counts(self):
        from report_profile import decode_report
        for version in (3, 4, 5):
            with self.subTest(version=version):
                fixture = write_fixture(self.directory / str(version), version=version,
                                        pending=0xffffffff, phase=255)
                report, profile = decode_report(fixture["raw"], fixture["manifest"])
                self.assertEqual(report["trap_r1"], 0xffffffff)
                self.assertIsNone(profile["pending_value"])
                self.assertEqual(profile["observations"], {})
                self.assertEqual(profile["pending_field_scope"], "trap R1")
                result = self.cli(fixture, independent=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                output = json.loads((fixture["run"] / "independent_validation.json").read_text())
                self.assertNotIn("pending_start_edges", output["extras"])
                self.assertNotIn("pending_action_edges", output["extras"])
                self.assertNotIn("rtc_rebases", output["extras"])

    def test_v5_accepts_each_actual_game_button_bit_and_rejects_logical_start_bits(self):
        from report_profile import decode_report
        fixture = write_fixture(self.directory)
        for pending in (0, 0x01000000, 0x02000000, 0x04000000, 0x08000000,
                        0x00000100, 0x00000200, 0x00000400, 0x00000800, 0x0f000f00):
            raw = bytearray(fixture["raw"])
            struct.pack_into(">I", raw, 68, pending)
            with self.subTest(pending=hex(pending)):
                _, profile = decode_report(raw, fixture["manifest"])
                self.assertEqual(profile["observations"]["pending_action_edges"], pending)
        for pending in (0x10, 0x20, 0x30, 0x80000000, 0x00008000):
            raw = bytearray(fixture["raw"])
            struct.pack_into(">I", raw, 68, pending)
            with self.subTest(invalid=hex(pending)), self.assertRaises(ValueError):
                decode_report(raw, fixture["manifest"])

    def test_v4_rejects_game_packed_pending_bits(self):
        from report_profile import decode_report
        fixture = write_fixture(self.directory, version=4, pending=0x08000000)
        with self.assertRaises(ValueError):
            decode_report(fixture["raw"], fixture["manifest"])

    def test_v5_rejects_mixed_flags_offsets_masks_and_missing_metadata(self):
        from report_profile import decode_report
        fixture = write_fixture(self.directory)
        edits = [("action_edge_latch_enabled", False), ("start_edge_latch_enabled", False),
                 ("compact_diagnostics", False), ("pending_start_report_offset", 68),
                 ("pending_action_report_offset", None), ("report_bytes", 328),
                 ("edge_profile", None)]
        for key, value in edits:
            manifest = copy.deepcopy(fixture["manifest"])
            manifest[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                decode_report(fixture["raw"], manifest)
        for key, value in (("pending_mask", 0x30), ("game_mask", 0x08000800),
                           ("pending_report_offset", 64), ("report_version", 4), ("name", "start")):
            manifest = copy.deepcopy(fixture["manifest"])
            manifest["edge_profile"][key] = value
            with self.subTest(edge_key=key), self.assertRaises(ValueError):
                decode_report(fixture["raw"], manifest)
        for key in ("report_version", "report_bytes", "pending_action_report_offset"):
            manifest = copy.deepcopy(fixture["manifest"])
            del manifest[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                decode_report(fixture["raw"], manifest)

    def test_wrong_alias_truncation_and_family_magic_are_rejected(self):
        from report_profile import decode_report
        fixture = write_fixture(self.directory)
        manifest = copy.deepcopy(fixture["manifest"])
        manifest["kernel_symbols"]["_twc_pending_start_edges"]["address"] += 4
        with self.assertRaises(ValueError):
            decode_report(fixture["raw"], manifest)
        for raw in (fixture["raw"][:167], fixture["raw"][:-1],
                    b"TWK5" + fixture["raw"][4:]):
            with self.subTest(length=len(raw)), self.assertRaises(ValueError):
                decode_report(raw, fixture["manifest"])

    def test_v5_requires_explicit_native_input_but_historical_v4_does_not(self):
        from report_profile import decode_report
        fixture = write_fixture(self.directory / "actions")
        for value in (False, None):
            manifest = copy.deepcopy(fixture["manifest"])
            if value is None:
                del manifest["native_input_enabled"]
            else:
                manifest["native_input_enabled"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                decode_report(fixture["raw"], manifest)
        historical = write_fixture(self.directory / "start", version=4, pending=0x10)
        del historical["manifest"]["native_input_enabled"]
        _, profile = decode_report(historical["raw"], historical["manifest"])
        self.assertEqual(profile["observations"]["pending_start_edges"], 0x10)


if __name__ == "__main__":
    unittest.main()
