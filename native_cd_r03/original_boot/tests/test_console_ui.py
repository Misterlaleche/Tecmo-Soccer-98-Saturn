"""Run the actual transient UI against frame scripts and durable-save outcomes."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class ConsoleUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="twc-console-ui-")
        cls.binary = Path(cls.temporary.name) / "ui-test"
        console = Path(__file__).resolve().parents[1] / "console"
        compiler = shutil.which("cc")
        if not compiler:
            raise unittest.SkipTest("A host C compiler is required")
        subprocess.run([compiler, "-std=c99", "-O2", "-Wall", "-Wextra",
                        "-Wno-unused-function", str(console / "tests/test_ui.c"),
                        str(console / "console_settings.c"), "-o", str(cls.binary)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_overlay_state_and_input_boundaries(self):
        for case in ("boot_missing", "boot_load", "boot_bad_packet",
                     "opening_start_is_not_new_game", "p2_new_game", "options_cancel",
                     "options_save", "save_error_does_not_apply", "defaults_cancel",
                     "crt_cancel", "crt_accept_save_clamps"):
            with self.subTest(case=case):
                result = subprocess.run([str(self.binary), case], capture_output=True,
                                        text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
