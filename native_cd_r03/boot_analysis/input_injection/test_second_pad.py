#!/usr/bin/env python3
"""Exercise the real SDL queue and deterministic second-pad launch boundary.

TWC_TEST_MEDNAFEN_APPDIR selects the supplied extracted Mednafen AppDir. Tests
that need SDL skip explicitly when that external runtime is unavailable.
"""
import json
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
APPDIR = Path(os.environ.get("TWC_TEST_MEDNAFEN_APPDIR", ROOT / "cd_environment/mednafen/AppDir"))


class SecondPadQueueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (APPDIR / "lib/libSDL2-2.0.so.0.3200.72").is_file():
            raise unittest.SkipTest("Set TWC_TEST_MEDNAFEN_APPDIR to the supplied SDL runtime")
        cls.temp = tempfile.TemporaryDirectory(prefix="twc_two_pad_queue_", dir="/tmp")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.build = Path(cls.temp.name)
        cls.library = cls.build / "libtwc_sdl_input.so"
        cls.probe = cls.build / "queue_event_probe"
        commands = [
            ["cc", "-std=c11", "-O2", "-fPIC", "-shared", "-Wall", "-Wextra", "-Werror",
             str(HERE / "sdl_event_inject.c"), "-ldl", "-o", str(cls.library)],
            ["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", str(HERE / "queue_event_probe.c"),
             "-L", str(APPDIR / "lib"), "-l:libSDL2-2.0.so.0.3200.72",
             "-Wl,--allow-shlib-undefined", "-o", str(cls.probe)],
        ]
        for command in commands:
            subprocess.run(command, check=True, capture_output=True, text=True)

    def observe(self, schedule):
        with tempfile.TemporaryDirectory(dir=self.build) as tmp:
            script, log = Path(tmp) / "input.events", Path(tmp) / "events.jsonl"
            script.write_text(schedule)
            env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy",
                       LD_LIBRARY_PATH=str(APPDIR / "lib"), LD_PRELOAD=str(self.library),
                       CROSS_LIBC_DLOPEN_ROOT=str(APPDIR), TWC_SDL_EVENT_SCRIPT=str(script),
                       TWC_SDL_EVENT_LOG=str(log))
            completed = subprocess.run([str(APPDIR / "lib/ld-linux-x86-64.so.2"),
                                        "--library-path", str(APPDIR / "lib"), str(self.probe)],
                                       env=env, capture_output=True, text=True, timeout=5)
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            observed = json.loads(completed.stdout)
            records = [json.loads(line) for line in log.read_text().splitlines()]
            return observed, records

    def test_all_second_pad_controls_reach_actual_sdl_queue(self):
        # Removing a P2 scancode from the production allowlist loses all events;
        # incorrect keycode conversion is independently caught by literal SDLK values.
        observed, records = self.observe(
            "5 104 1\n10 104 0\n15 105 1\n20 105 0\n25 106 1\n30 106 0\n"
            "35 107 1\n40 107 0\n45 108 1\n50 108 0\n55 109 1\n60 109 0\n"
            "65 110 1\n70 110 0\n75 111 1\n80 111 0\n85 112 1\n90 112 0\n")
        expected = [(104, 1), (104, 0), (105, 1), (105, 0), (106, 1), (106, 0),
                    (107, 1), (107, 0), (108, 1), (108, 0), (109, 1), (109, 0),
                    (110, 1), (110, 0), (111, 1), (111, 0), (112, 1), (112, 0)]
        self.assertEqual([(e["scancode"], e["down"]) for e in observed["events"]], expected)
        self.assertEqual([e["sym"] for e in observed["events"]][::2],
                         [1073741928, 1073741929, 1073741930, 1073741931, 1073741932,
                          1073741933, 1073741934, 1073741935, 1073741936])
        self.assertTrue(observed["sdl_device_state_unchanged"])
        self.assertEqual(records[-1]["type"], "script_complete")
        self.assertTrue(all(e["push_result"] == 1 for e in records if e["type"] == "key_event"))

    def test_overlapping_first_and_second_pad_holds_are_distinct(self):
        observed, records = self.observe("5 89 1\n10 106 1\n20 89 0\n30 106 0\n")
        self.assertEqual([(e["scancode"], e["down"]) for e in observed["events"]],
                         [(89, 1), (106, 1), (89, 0), (106, 0)])
        self.assertEqual(records[-1]["type"], "script_complete")

    def test_existing_first_pad_coin_start_sequence_is_unchanged(self):
        observed, records = self.observe("5 95 1\n10 95 0\n20 40 1\n30 40 0\n")
        self.assertEqual([(e["scancode"], e["down"]) for e in observed["events"]],
                         [(95, 1), (95, 0), (40, 1), (40, 0)])
        self.assertEqual(records[-1]["type"], "script_complete")

    def test_reset_power_quit_and_debug_keys_are_rejected_before_any_event(self):
        for scancode in (41, 58, 67, 68, 69, 72):
            with self.subTest(scancode=scancode):
                observed, records = self.observe(f"5 104 1\n10 104 0\n20 {scancode} 1\n30 {scancode} 0\n")
                self.assertEqual(observed["events"], [])
                self.assertEqual([r["type"] for r in records], ["injector_error"])

    def test_second_pad_press_without_release_is_rejected_before_any_event(self):
        observed, records = self.observe("5 104 1\n10 104 0\n20 106 1\n")
        self.assertEqual(observed["events"], [])
        self.assertEqual([r["type"] for r in records], ["injector_error"])


class SecondPadLauncherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="twc_two_pad_launch_", dir="/tmp")
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.home = self.path / "emulator_state"
        self.home.mkdir()
        self.config = self.home / "mednafen.cfg"
        self.config_text = (
            "command.reset keyboard 0x0 67\ncommand.power keyboard 0x0 68\n"
            "command.exit keyboard 0x0 69\nss.input.port1 gamepad\n"
            "ss.input.port1.gamepad.a keyboard 0x0 89\nss.input.port1.gamepad.start keyboard 0x0 40\n"
            "ss.input.port2 gamepad\nss.input.port2.gamepad.a \nss.input.port2.gamepad.ls \n")
        self.config.write_text(self.config_text)
        self.capture = self.path / "actual_launch.json"
        self.runtime = self.path / "observe_launch.py"
        self.runtime.write_text("#!" + sys.executable + "\nimport json, os, sys\n"
                                "from pathlib import Path\n"
                                "Path(os.environ['TWC_TEST_CAPTURE']).write_text(json.dumps(sys.argv[1:]))\n")
        self.runtime.chmod(0o755)
        self.env = dict(os.environ, MEDNAFEN_HOME=str(self.home),
                        TWC_MEDNAFEN_REAL=str(self.runtime), TWC_TEST_CAPTURE=str(self.capture))
        self.receipt = self.home / "two_pad_launcher.json"

    def launch(self, extra=()):
        return subprocess.run([sys.executable, str(HERE / "mednafen_two_pads.py"),
                               "-video.driver", "softfb", *extra, "/tmp/game.cue"],
                              env=self.env, capture_output=True, text=True, timeout=5)

    def test_launcher_passes_fixed_second_pad_mapping_and_preserves_existing_config(self):
        result = self.launch()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(self.capture.read_text()), [
            "-filesys.path_pgconfig", str(self.home / "pgconfig"),
            "-ss.input.port2", "gamepad",
            "-ss.input.port2.gamepad.ls", "keyboard 0x0 104",
            "-ss.input.port2.gamepad.start", "keyboard 0x0 105",
            "-ss.input.port2.gamepad.a", "keyboard 0x0 106",
            "-ss.input.port2.gamepad.b", "keyboard 0x0 107",
            "-ss.input.port2.gamepad.c", "keyboard 0x0 108",
            "-ss.input.port2.gamepad.up", "keyboard 0x0 109",
            "-ss.input.port2.gamepad.down", "keyboard 0x0 110",
            "-ss.input.port2.gamepad.left", "keyboard 0x0 111",
            "-ss.input.port2.gamepad.right", "keyboard 0x0 112",
            "-ss.input.port2.gamepad.x", "", "-ss.input.port2.gamepad.y", "",
            "-ss.input.port2.gamepad.z", "", "-ss.input.port2.gamepad.rs", "",
            "-video.driver", "softfb", "/tmp/game.cue"])
        self.assertEqual(self.config.read_text(), self.config_text)
        receipt = json.loads(self.receipt.read_text())
        self.assertEqual(receipt["config_before_sha256"], hashlib.sha256(self.config_text.encode()).hexdigest())
        self.assertEqual(receipt["configuration_source"], "existing_destination_config")
        self.assertEqual(receipt["command_collisions"], [])

    def test_fresh_destination_copies_explicit_reference_config(self):
        self.config.unlink()
        reference = self.path / "reference.cfg"
        reference.write_text(self.config_text)
        self.env["TWC_TWO_PAD_BASE_CONFIG"] = str(reference)
        result = self.launch()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.config.read_text(), self.config_text)
        self.assertEqual(reference.read_text(), self.config_text)
        self.assertEqual(json.loads(self.receipt.read_text())["configuration_source"], "copied_reference_config")

    def test_command_collision_rejects_launch_before_any_override(self):
        self.config.write_text(self.config_text + "command.reset keyboard 0x0 104\n")
        original = self.config.read_bytes()
        result = self.launch()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("collision", result.stderr.lower())
        self.assertFalse(self.capture.exists())
        self.assertEqual(self.config.read_bytes(), original)

    def test_first_pad_collision_rejects_launch(self):
        self.config.write_text(self.config_text + "ss.input.port1.gamepad.b keyboard 0x0 106\n")
        result = self.launch()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("collision", result.stderr.lower())
        self.assertFalse(self.capture.exists())

    def test_forwarded_command_mapping_cannot_bypass_collision_check(self):
        for option in ("-command.reset", "--command.reset"):
            with self.subTest(option=option):
                result = self.launch((option, "keyboard 0x0 104"))
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.capture.exists())

    def test_forwarded_controller_mapping_cannot_replace_the_fixed_profile(self):
        for option in ("-ss.input.port2.gamepad.a", "--ss.input.port2.gamepad.a"):
            with self.subTest(option=option):
                result = self.launch((option, "keyboard 0x0 89"))
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.capture.exists())

    def test_forwarded_override_config_cannot_bypass_collision_check(self):
        override = self.path / "override.cfg"
        override.write_text("command.reset keyboard 0x0 104\n")
        for option in ("-ovconfig", "--ovconfig"):
            with self.subTest(option=option):
                result = self.launch((option, str(override)))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("ovconfig", result.stderr)
                self.assertFalse(self.capture.exists())
                self.assertFalse(self.receipt.exists())

    def test_forwarded_external_game_config_directory_is_rejected(self):
        external = self.path / "unchecked_pgconfig"
        external.mkdir()
        (external / "game.ss.cfg").write_text("command.reset keyboard 0x0 104\n")
        for option in ("-filesys.path_pgconfig", "--filesys.path_pgconfig"):
            with self.subTest(option=option):
                result = self.launch((option, str(external)))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("pgconfig", result.stderr)
                self.assertFalse(self.capture.exists())
                self.assertFalse(self.receipt.exists())

    def test_forwarded_audited_game_config_directory_is_allowed(self):
        audited = self.home / "pgconfig"
        audited.mkdir()
        (audited / "game.ss.cfg").write_text("command.reset keyboard 0x0 67\n")
        result = self.launch(("-filesys.path_pgconfig", str(audited)))
        self.assertEqual(result.returncode, 0, result.stderr)
        actual = json.loads(self.capture.read_text())
        index = actual.index("-filesys.path_pgconfig")
        self.assertEqual(actual[index + 1], str(audited))
        checked = json.loads(self.receipt.read_text())["configs_checked"]
        self.assertIn(str(audited / "game.ss.cfg"), [entry["path"] for entry in checked])

    def test_forwarded_game_config_directory_requires_a_value(self):
        result = self.launch(("-filesys.path_pgconfig",))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("pgconfig", result.stderr)
        self.assertFalse(self.capture.exists())
        self.assertFalse(self.receipt.exists())

    def test_module_overlay_cannot_replace_the_independent_second_pad_key(self):
        (self.home / "ss.cfg").write_text("ss.input.port2.gamepad.a keyboard 0x0 89\n")
        result = self.launch()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("profile", result.stderr)
        self.assertFalse(self.capture.exists())
        self.assertFalse(self.receipt.exists())

    def test_game_overlay_cannot_disable_the_second_pad(self):
        game_configs = self.home / "pgconfig"
        game_configs.mkdir()
        (game_configs / "game.ss.cfg").write_text("ss.input.port2 none\n")
        result = self.launch()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("profile", result.stderr)
        self.assertFalse(self.capture.exists())

    def test_overlay_cannot_clear_the_second_pad_a_binding(self):
        (self.home / "ss.cfg").write_text("ss.input.port2.gamepad.a \n")
        result = self.launch()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("profile", result.stderr)
        self.assertFalse(self.capture.exists())

    def test_reference_config_used_as_an_overlay_is_still_checked_as_an_overlay(self):
        self.config.unlink()
        reference = self.home / "ss.cfg"
        reference.write_text(self.config_text)
        self.env["TWC_TWO_PAD_BASE_CONFIG"] = str(reference)
        result = self.launch()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("profile", result.stderr)
        self.assertFalse(self.capture.exists())
        self.assertFalse(self.config.exists())

    def test_matching_module_overlay_is_allowed(self):
        (self.home / "ss.cfg").write_text(
            "ss.input.port2 gamepad\nss.input.port2.gamepad.a keyboard 0x0 106\n"
            "ss.input.port2.gamepad.x \n")
        result = self.launch()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.capture.exists())

    def test_overlay_cannot_redirect_to_unchecked_game_configs(self):
        external = self.path / "unchecked_pgconfig"
        external.mkdir()
        (self.home / "ss.cfg").write_text("filesys.path_pgconfig " + str(external) + "\n")
        result = self.launch()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("pgconfig", result.stderr)
        self.assertFalse(self.capture.exists())

    def test_base_game_config_directory_is_pinned_to_the_audited_destination(self):
        self.config.write_text(self.config_text + "filesys.path_pgconfig /tmp/unchecked_pgconfig\n")
        original = self.config.read_bytes()
        result = self.launch()
        self.assertEqual(result.returncode, 0, result.stderr)
        actual = json.loads(self.capture.read_text())
        self.assertIn("-filesys.path_pgconfig", actual)
        index = actual.index("-filesys.path_pgconfig")
        self.assertEqual(actual[index + 1], str(self.home / "pgconfig"))
        self.assertEqual(self.config.read_bytes(), original)

    def test_fresh_reference_cannot_redirect_capture_via_filename_template(self):
        self.config.unlink()
        reference = self.path / "reference.cfg"
        self.env["TWC_TWO_PAD_BASE_CONFIG"] = str(reference)
        for key in ("filesys.fname_state", "filesys.fname_sav", "filesys.fname_savbackup"):
            with self.subTest(setting=key):
                for generated in (self.config, self.receipt, self.capture):
                    generated.unlink(missing_ok=True)
                reference.write_text(self.config_text + key + " /tmp/source_capture_file\n")
                original = reference.read_bytes()
                result = self.launch()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("filename", result.stderr)
                self.assertFalse(self.capture.exists())
                self.assertFalse(self.receipt.exists())
                self.assertFalse(self.config.exists())
                self.assertEqual(reference.read_bytes(), original)

    def test_overlay_cannot_redirect_state_writes_after_capture_runner_options(self):
        (self.home / "ss.cfg").write_text("filesys.path_state /tmp/source_states\n")
        result = self.launch(("-filesys.path_state", str(self.home / "mcs")))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("capture", result.stderr)
        self.assertFalse(self.capture.exists())
        self.assertFalse(self.receipt.exists())

    def test_standard_capture_filename_templates_are_allowed(self):
        templates = ("filesys.fname_state %f.%M%X\nfilesys.fname_sav %f.%M%x\n"
                     "filesys.fname_savbackup %f.%m%z%p.%x\n")
        self.config.write_text(self.config_text + templates)
        (self.home / "ss.cfg").write_text(templates)
        result = self.launch()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.capture.exists())

    def test_existing_launch_receipt_is_never_overwritten(self):
        self.receipt.write_text("historical receipt\n")
        result = self.launch()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.receipt.read_text(), "historical receipt\n")
        self.assertFalse(self.capture.exists())

    def test_missing_fresh_reference_config_rejects_launch(self):
        self.config.unlink()
        self.env.pop("TWC_TWO_PAD_BASE_CONFIG", None)
        result = self.launch()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("TWC_TWO_PAD_BASE_CONFIG", result.stderr)
        self.assertFalse(self.capture.exists())


if __name__ == "__main__":
    unittest.main()
