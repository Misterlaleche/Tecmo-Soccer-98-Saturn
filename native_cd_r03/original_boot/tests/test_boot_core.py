"""Use the actual Jo makefile and pinned source, without compiling a disc."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

BOOT = Path(__file__).resolve().parents[1]
SDK = BOOT.parents[1] / "cd_environment/sdk/joengine-2026.7"


class BootCore(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name)
        self.engine = self.project / "engine"
        self.engine.mkdir()
        (self.project / "console").mkdir()
        shutil.copyfile(BOOT / "makefile", self.project / "makefile")
        shutil.copyfile(BOOT / "console/prepare_boot_core.py", self.project / "console/prepare_boot_core.py")
        shutil.copyfile(SDK / "jo_engine/core.c", self.engine / "core.c")
        (self.project / "inspect.mk").write_text("objects:\n\t@echo $(OBJS)\n")

    def make(self, mode, target, *opts, check=True):
        return subprocess.run(
            ["make", "--no-print-directory", "-f", "makefile", "-f", "inspect.mk",
             f"TWC_CONSOLE_MODE={mode}", f"JO_ENGINE_SRC_DIR={self.engine}",
             f"COMPILER_DIR={SDK / 'Compiler'}", *opts, target],
            cwd=self.project, check=check, capture_output=True, text=True)

    def test_only_console_replaces_the_ordered_core_object_and_compiles_it_normally(self):
        stock = self.make(0, "objects").stdout.split()
        candidate = self.make(1, "objects").stdout.split()
        original = str(self.engine / "core.o")
        self.assertEqual(stock.count(original), 1)
        self.assertNotIn("build/jo_core_boot.o", stock)
        stock[stock.index(original)] = "build/jo_core_boot.o"
        self.assertEqual(candidate, stock)
        console_command = self.make(1, "build/jo_core_boot.o", "-n").stdout.splitlines()[-1]
        stock_command = self.make(1, original, "-n").stdout.splitlines()[-1]
        self.assertEqual(console_command.replace("build/jo_core_boot.", str(self.engine / "core.")), stock_command)
        self.assertIn("-flto", console_command)

    def test_newer_stale_object_is_recompiled_from_the_checked_source(self):
        target = "build/jo_core_boot.o"
        self.make(1, "build/jo_core_boot.c")
        source = self.project / "build/jo_core_boot.c"
        obj = self.project / target
        obj.write_bytes(b"stale stock object")
        now = obj.stat().st_mtime_ns
        os.utime(source, ns=(now - 2_000_000_000, now - 2_000_000_000))
        self.assertGreater(obj.stat().st_mtime_ns, source.stat().st_mtime_ns)
        # Capture the implicit SDK recipe's actual C input and output target.
        compiler = self.project / "record_compile.py"
        compiler.write_text("import hashlib, json, pathlib, sys\n"
                            "source = pathlib.Path(sys.argv[1])\n"
                            "out = pathlib.Path(sys.argv[sys.argv.index('-o') + 1])\n"
                            "out.write_text(json.dumps([str(source), hashlib.sha256(source.read_bytes()).hexdigest()]))\n")
        self.make(1, target, f"CC={sys.executable} {compiler}")
        self.assertEqual(json.loads(obj.read_bytes()),
                         ["build/jo_core_boot.c", hashlib.sha256(source.read_bytes()).hexdigest()])

    def test_generation_preserves_every_other_byte_and_rejects_an_unknown_sdk(self):
        upstream = self.engine / "core.c"
        original = upstream.read_bytes()
        new = self.project / "build/jo_core_boot.c"
        target = new.relative_to(self.project).as_posix()
        self.make(1, target)
        expected = new.read_bytes()
        start = expected.index(b"/* Preserve the requested display state")
        handler = expected.index(b"void            __jo_core_error(char", start)
        restored = expected[:start] + expected[handler:]
        self.assertEqual(restored.count(b"    twc_boot_suspend_error();"), 2)
        restored = restored.replace(b"    twc_boot_suspend_error();", b"    jo_core_suspend();")
        restored = restored.replace(b"    jo_core_tv_off();\n#ifdef JO_DEBUG\n    if (!is_memory_ok)",
                                    b"    jo_core_tv_on();\n#ifdef JO_DEBUG\n    if (!is_memory_ok)")
        self.assertEqual(restored, original)
        self.assertEqual(upstream.read_bytes(), original)
        mtime = new.stat().st_mtime_ns
        again = self.make(1, target)
        receipt = json.loads(again.stdout.splitlines()[-1])
        self.assertEqual(receipt["generated_core_sha256"], hashlib.sha256(expected).hexdigest())
        self.assertEqual(new.stat().st_mtime_ns, mtime)
        verify = [sys.executable, str(self.project / "console/prepare_boot_core.py"),
                  str(upstream), str(new), "--verify-only"]
        subprocess.run(verify, capture_output=True, check=True)
        new.write_bytes(original)
        self.assertNotEqual(subprocess.run(verify, capture_output=True).returncode, 0)
        self.assertEqual(new.read_bytes(), original)
        self.make(1, target)
        upstream.write_bytes(original + b"\n")
        failed = self.make(1, target, check=False)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("Unexpected Jo core.c", failed.stderr)
        self.assertEqual(new.read_bytes(), expected)


    def test_stock_error_paints_suspends_and_restores_requested_visibility(self):
        self.make(1, "build/jo_core_boot.c")
        generated = (self.project / "build/jo_core_boot.c").read_text()
        start = generated.index("static void twc_boot_publish_error_display(")
        end = generated.index("\n#ifdef JO_CORE_EXCEPTION_SCREEN", start)
        suspend = generated.index("void            jo_core_suspend(void)")
        suspended_end = generated.index("\n}\n#endif", suspend) + 2
        (self.project / "error.inc").write_text(generated[start:end] + "\n" + generated[suspend:suspended_end])
        for printf in (False, True):
            with self.subTest(printf=printf):
                executable = self.project / "error-test"
                subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror",
                                *(["-DJO_COMPILE_WITH_PRINTF_SUPPORT"] if printf else []),
                                "-I", str(self.project), str(BOOT / "tests/boot_core_error.c"),
                                "-o", str(executable)], check=True)
                subprocess.run([executable], check=True, timeout=5)
