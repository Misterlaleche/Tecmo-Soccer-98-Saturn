"""Exercise resident console flow with MMIO/EPR boundary models on the host."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class ConsoleGatewayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="twc-console-gateway-")
        cls.binary = Path(cls.temporary.name) / "gateway-test"
        source = Path(__file__).resolve().parents[1] / "console/tests/test_gateway.c"
        compiler = shutil.which("cc")
        if not compiler:
            raise unittest.SkipTest("A host C compiler is required")
        subprocess.run([compiler, "-std=c99", "-O2", "-Wall", "-Wextra",
                        "-Wno-unused-function", str(source), "-o", str(cls.binary)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_console_flow_boundaries(self):
        for case in ("boot", "title_cancel", "attract_request", "title_auto_p2",
                     "new_game_both", "bad_start", "invalid_ui", "bad_state",
                     "dispatch_to_title", "dispatch_cancel", "dispatch_game_return", "prompt_queue"):
            with self.subTest(case=case):
                result = subprocess.run([str(self.binary), case], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
