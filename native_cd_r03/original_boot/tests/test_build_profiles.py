"""Pure option checks: these tests never compile or write a disc."""
import contextlib
import importlib.util
import io
from pathlib import Path
import unittest

BOOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_original", BOOT / "build_original.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
NATIVE = ["--retail-handoff", "--native-input", "--native-backup"]


class BuildProfiles(unittest.TestCase):
    def parse(self, arguments):
        self.assertTrue(hasattr(build, "parse_args"),
                        "Build profiles must be validated before any output mutation")
        return build.parse_args(arguments)

    def rejected(self, arguments, expected):
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors), self.assertRaises(SystemExit) as raised:
            self.parse(arguments)
        self.assertEqual(raised.exception.code, 2)
        self.assertIn(expected, errors.getvalue())

    def test_default_keeps_original_layout_and_trap(self):
        args = self.parse([])
        self.assertFalse(args.transient_boot)
        self.assertFalse(args.timing_full)
        self.assertFalse(args.timing_begin)
        self.assertFalse(args.console_mode)

    def test_console_requires_complete_production_profile(self):
        self.rejected(["--console-mode"], "--console-mode requires")

    def test_demo_loop_requires_console(self):
        self.rejected(["--console-demo-loop"], "--console-demo-loop requires --console-mode")

    def test_demo_loop_is_an_explicit_console_resource_adaptation(self):
        profile = NATIVE + ["--game-adapters", "--transient-boot", "--timing-full",
                           "--start-edge-latch", "--action-edge-latch", "--rtc-io-rebase",
                           "--input-before-intback", "--console-mode"]
        self.assertFalse(self.parse(profile).console_demo_loop)
        self.assertTrue(self.parse(profile + ["--console-demo-loop"]).console_demo_loop)

    def test_console_is_explicit_on_full_native_profile(self):
        args = self.parse(NATIVE + ["--game-adapters", "--transient-boot",
                                   "--timing-full", "--start-edge-latch",
                                   "--action-edge-latch", "--rtc-io-rebase",
                                   "--input-before-intback", "--console-mode"])
        self.assertTrue(args.console_mode)

    def test_asset_compression_cannot_enable_itself_without_console(self):
        self.rejected(["--console-cd-compression"], "--console-cd-compression requires --console-mode")

    def test_asset_compression_is_explicit_for_the_console_profile(self):
        profile = NATIVE + ["--game-adapters", "--transient-boot", "--timing-full",
                           "--start-edge-latch", "--action-edge-latch", "--rtc-io-rebase",
                           "--input-before-intback", "--console-mode"]
        self.assertFalse(self.parse(profile).console_cd_compression)
        assets = self.parse(profile + ["--console-cd-compression"])
        self.assertTrue(assets.console_cd_compression)
        self.assertFalse(assets.console_boot_jolz)
        self.assertTrue(self.parse(profile + ["--console-cd-compression", "--console-boot-jolz"]).console_boot_jolz)

    def test_jolz_diagnostic_requires_console_and_asset_compression(self):
        for other_flags in ([], ["--console-mode"], ["--console-cd-compression"]):
            with self.subTest(other_flags=other_flags):
                self.rejected(other_flags + ["--console-boot-jolz"],
                              "--console-boot-jolz requires --console-mode and --console-cd-compression")

    def test_kit_cache_requires_console_and_remains_independent_of_compression(self):
        self.rejected(["--console-kit-cache"], "--console-kit-cache requires --console-mode")
        profile = NATIVE + ["--game-adapters", "--transient-boot", "--timing-full",
                           "--start-edge-latch", "--action-edge-latch", "--rtc-io-rebase",
                           "--input-before-intback", "--console-mode"]
        raw = self.parse(profile+["--console-kit-cache"])
        self.assertTrue(raw.console_kit_cache)
        self.assertFalse(raw.console_cd_compression)
        self.assertFalse(self.parse(profile+["--console-cd-compression"]).console_kit_cache)

    def test_full_profile_is_explicit_and_preserves_start_report(self):
        args = self.parse(NATIVE + ["--transient-boot", "--timing-full",
                                   "--start-edge-latch", "--rtc-io-rebase"])
        self.assertTrue(args.transient_boot and args.timing_full)
        self.assertTrue(args.compact_diagnostics and args.start_edge_latch)
        self.assertFalse(args.timing_begin)
        self.assertFalse(args.action_edge_latch)

    def test_actions_extend_explicit_native_start_profile(self):
        args = self.parse(NATIVE + ["--start-edge-latch", "--action-edge-latch"])
        self.assertTrue(args.action_edge_latch and args.start_edge_latch)
        self.assertTrue(args.native_input and args.compact_diagnostics)

    def test_actions_cannot_bypass_start_transport(self):
        self.rejected(NATIVE + ["--action-edge-latch"],
                      "--action-edge-latch requires --start-edge-latch")

    def test_actions_cannot_bypass_native_input(self):
        self.rejected(["--start-edge-latch", "--action-edge-latch"],
                      "--start-edge-latch requires --native-input")

    def test_layout_can_change_without_enabling_timing(self):
        args = self.parse(["--transient-boot"])
        self.assertTrue(args.transient_boot)
        self.assertFalse(args.timing_full or args.timing_begin)

    def test_old_begin_profile_remains_valid(self):
        args = self.parse(NATIVE + ["--timing-begin"])
        self.assertTrue(args.timing_begin)
        self.assertFalse(args.timing_full or args.transient_boot)

    def test_begin_and_full_are_mutually_exclusive(self):
        self.rejected(NATIVE + ["--timing-begin", "--timing-full"],
                      "--timing-full and --timing-begin are mutually exclusive")

    def test_full_requires_actual_backup_profile(self):
        self.rejected(["--retail-handoff", "--native-input", "--timing-full"],
                      "--timing-full requires --native-backup")

    def test_transient_layout_does_not_bypass_backup_dependency(self):
        self.rejected(["--transient-boot", "--timing-full"],
                      "--timing-full requires --native-backup")

    def test_existing_native_input_dependency_is_retained(self):
        self.rejected(["--native-input", "--transient-boot"],
                      "--native-input requires --retail-handoff")

    def test_existing_backup_dependency_is_retained(self):
        self.rejected(["--native-backup", "--timing-full"],
                      "--native-backup requires --native-input")

    def test_full_without_transient_defers_capacity_to_linker(self):
        args = self.parse(NATIVE + ["--timing-full"])
        self.assertTrue(args.timing_full)
        self.assertFalse(args.transient_boot)


if __name__ == "__main__":
    unittest.main()
