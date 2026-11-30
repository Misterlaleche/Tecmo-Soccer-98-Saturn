"""Exercise build report finalization without compiling a Saturn target."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

BOOT = Path(__file__).resolve().parents[1]


class BootBuildCompletion(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name)
        self.project = self.repo / "native_cd_r03/original_boot"
        self.project.mkdir(parents=True)
        shutil.copy2(BOOT / "build_original.py", self.project)
        self.sdk = self.repo / "sdk"
        bindir = self.sdk / "Compiler/LINUX/bin"
        bindir.mkdir(parents=True)
        compiler = bindir / "sh-none-elf-gcc-8.2.0"
        compiler.write_text('#!/bin/sh\nwhile [ "$#" -gt 1 ]; do\n'
                            '  if [ "$1" = "-o" ]; then echo object > "$2"; exit 0; fi\n  shift\ndone\nexit 1\n')
        objcopy = bindir / "sh-none-elf-objcopy"
        objcopy.write_text('#!/bin/sh\nfor last do :; done\necho section > "$last"\n')
        for tool in (compiler, objcopy):
            tool.chmod(0o755)
        (self.project / "console").mkdir()
        (self.project / "prepare_payload.py").write_text(
            "from pathlib import Path\nPath('payload_manifest.json').write_text('{\"new_program\":true}')\n")
        (self.project / "console/boot_program.py").write_text("raise SystemExit(42)\n")
        self.verification = self.project / "disc_verification.json"
        self.verification.write_text('{"passed":true,"checks":{"previous":true}}')
        self.report = self.project / "build_report.json"
        self.report.write_text('{"completed":true,"kernel_only":false}')
        (self.project / "game.iso").write_bytes(b"previous disc")

    def build(self, *args):
        return subprocess.run([sys.executable, str(self.project / "build_original.py"), *args],
                              env=dict(os.environ, JO_SDK_DIR=str(self.sdk)), capture_output=True, text=True)

    def test_silent_child_failure_invalidates_previous_disc_before_freeze(self):
        result = self.build()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(json.loads((self.project / "payload_manifest.json").read_text()), {"new_program": True})
        report = json.loads(self.report.read_text())
        self.assertEqual(report["diagnostics"], [])
        self.assertFalse(self.verification.exists(), "previous passed verification survived a failed build")
        self.assertIs(report["completed"], False)
        self.assertEqual(report["artifacts"], [])

    def test_kernel_only_success_identifies_its_own_artifacts(self):
        result = self.build("--kernel-only")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(self.report.read_text())
        self.assertFalse(self.verification.exists(), "kernel-only result still carries a disc verification")
        self.assertIs(report["completed"], True)
        self.assertIs(report["kernel_only"], True)
        names = {row["name"] for row in report["artifacts"]}
        self.assertIn("build/kernel.bin", names)
        self.assertNotIn("game.iso", names)


if __name__ == "__main__":
    unittest.main()
