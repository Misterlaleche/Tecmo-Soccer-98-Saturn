"""Exercise mastering and the actual reader/adapter/decoder with bounded host I/O."""
import contextlib
import hashlib
import io
import runpy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from test_boot_presentation import function

BOOT = Path(__file__).resolve().parents[1]
EPR = BOOT.parents[1] / "intake_r02/recovered/epr20819.24"
MOTION = BOOT.parent / "assets/filesystem/MOTION.DAT"
HELPER = BOOT / "console/prepare_streams.py"


class TableTransport(unittest.TestCase):
    def setUp(self):
        if not EPR.exists():
            self.skipTest("Local World Cup EPR required")
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name)
        self.build = self.project / "build"
        self.build.mkdir()
        cd = self.project / "cd"
        cd.mkdir()
        (cd / "MOTION.DAT").write_bytes(MOTION.read_bytes())
        self.program = cd / "PROGRAM.BIN"
        self.program.write_bytes(EPR.read_bytes()[0x4000:0xfc000])
        self.manifest = self.project / "payload_manifest.json"
        self.base = {"console_mode_enabled": True, "expected_iso_file_count": 243,
                     "resources": [{"name": "ACTI_TBL.DAT"}]}
        self.manifest.write_text(json.dumps(self.base))
        self.target = cd / "STREAMS.BIN"

    def run_helper(self, action, *args, ok=True):
        self.assertTrue(HELPER.is_file(), "Mastering must implement the stream preparation and install phases")
        run = subprocess.run([sys.executable, str(HELPER), action, "--project", str(self.project), *args],
                             capture_output=True, text=True)
        if ok:
            self.assertEqual(run.returncode, 0, run.stderr)
        else:
            self.assertNotEqual(run.returncode, 0)

    def prepare(self):
        self.run_helper("prepare", "--epr", str(EPR))

    def test_prepared_parts_preserve_patched_program_and_publish_once(self):
        self.prepare()
        # Patches outside the two audited spans are permitted.
        program = bytearray(self.program.read_bytes())
        program[0] ^= 1
        self.program.write_bytes(program)
        for _ in range(2):
            self.run_helper("install")
        report = json.loads(self.manifest.read_bytes())
        self.assertEqual(report["resources"], self.base["resources"])
        self.assertEqual(report["expected_iso_file_count"], 244)
        transport = report["stream_transport"]
        self.assertEqual(transport["stored_sha256"], hashlib.sha256(self.target.read_bytes()).hexdigest())
        self.assertEqual([(p["name"], p["raw_bytes"], p["fnv1a32"]) for p in transport["parts"]],
                         [("ACCT_TBL", 229376, "38d4533c"), ("CAPA_TBL", 32768, "98a6882f"),
                          ("MOTION_PREFIX", 229376, "2d4ac117"), ("MOTION_PATCH", 53248, "ed52836d")])
        self.assertEqual([(p.get("encoding"), p["stored_bytes"]) for p in transport["parts"]],
                         [("TWZ1", 13024), ("TWZ1", 3400), ("TWZ2", 135932), ("TWZ2", 24664)])
        self.assertEqual([p["offset"] % 2048 for p in transport["parts"]], [0, 0, 0, 0])
        self.assertEqual(self.program.read_bytes(), program)
        for parent in (self.build, self.project, self.target.parent):
            (parent / "STREAMS.BIN.tmp").write_bytes(b"partial")
        self.run_helper("raw")
        self.assertFalse(self.target.exists())
        self.assertFalse(any(self.project.rglob("*.tmp")))
        self.assertFalse(list(self.build.iterdir()))
        self.assertEqual(json.loads(self.manifest.read_bytes()), self.base)

    def test_complete_motion_source_required_even_for_unstored_spans(self):
        self.prepare()
        motion = self.project / "cd/MOTION.DAT"
        damaged = bytearray(motion.read_bytes())
        damaged[0x40000] ^= 1
        motion.write_bytes(damaged)
        self.run_helper("install", ok=False)
        self.assertFalse(self.target.exists())
        self.run_helper("prepare", "--epr", str(EPR), "--motion", str(motion), ok=False)

    def test_final_program_change_inside_overlapping_tables_rejects_install(self):
        self.prepare()
        program = bytearray(self.program.read_bytes())
        program[0xc0000 - 0x4000] ^= 1
        self.program.write_bytes(program)
        self.run_helper("install", ok=False)
        self.assertFalse(self.target.exists())
        self.assertEqual(json.loads(self.manifest.read_bytes()), self.base)

    def test_unverified_epr_cannot_prepare_parts(self):
        bad = self.project / "bad-epr"
        data = bytearray(EPR.read_bytes())
        data[0] ^= 1
        bad.write_bytes(data)
        self.run_helper("prepare", "--epr", str(bad), ok=False)
        self.assertFalse(list(self.build.iterdir()))

    def test_iso_completion_requires_the_current_exact_auxiliary(self):
        self.prepare()
        self.run_helper("install")
        check = runpy.run_path(str(BOOT / "build_original.py"))["check_verified_stream_transport"]
        data = self.target.read_bytes()
        row = {"iso_path": "/STREAMS.BIN;1", "matches_source": True, "bytes": len(data),
               "sha256": hashlib.sha256(data).hexdigest()}
        check(self.project, {"files": [row]})
        for wrong in ({"iso_path": "/STREAMS.BIN;2"}, {"matches_source": False},
                      {"bytes": len(data)-1}, {"sha256": "0"*64}):
            with self.assertRaises(ValueError):
                check(self.project, {"files": [dict(row, **wrong)]})
        with self.assertRaises(ValueError):
            check(self.project, {"files": []})

    def complete_host_build(self, damage=None, kernel_only=False, boot_jolz=False):
        # The files are real outputs of prepare/install. Substitute the external
        # compiler/disc processes and inject the fault immediately after ISO extraction.
        builder = runpy.run_path(str(BOOT / "build_original.py"))
        args = builder["parse_args"](["--console-mode", "--console-cd-compression", "--retail-handoff",
            "--game-adapters", "--native-input", "--native-backup", "--rtc-io-rebase", "--start-edge-latch",
            "--action-edge-latch", "--timing-full", "--transient-boot", "--input-before-intback",
            *(["--console-boot-jolz"] if boot_jolz else [])])
        args.kernel_only = kernel_only
        tail = self.project / "start_edges/twc_start_edges_tail.s"
        tail.parent.mkdir(exist_ok=True)
        tail.write_text("")
        (self.build / "start_edges_generated.s").write_text("")
        program = self.program.read_bytes()
        payload = json.loads(self.manifest.read_bytes())
        fnv = runpy.run_path(str(BOOT / "console/pack_assets.py"))["fnv"]
        payload.update(copied_bytes=len(program), program_sha256=hashlib.sha256(program).hexdigest(),
                       program_fnv1a32=f"{fnv(program):08x}")
        self.manifest.write_text(json.dumps(payload))
        header = self.project / "payload_generated.h"
        header.touch()
        run_real = subprocess.run

        def run_process(cmd, **kwargs):
            if len(cmd) > 1 and cmd[1].endswith("/console/boot_program.py"):
                run_real([sys.executable, str(BOOT / "console/boot_program.py"), *cmd[2:]], **kwargs)
            if len(cmd) > 1 and cmd[1].endswith("/build_project.py"):
                (self.build / "jo_core_boot.c").write_bytes(b"fixture launcher source")
                (self.build / "jo_core_boot.o").write_bytes(b"fixture launcher object")
            if kernel_only and damage and cmd[-2:] == ["-o", str(self.build / "kernel.elf")]:
                damage()
            if len(cmd) > 1 and cmd[1].endswith("/verify_disc.py"):
                files = [{"iso_path": "/" + path.name + ";1", "matches_source": True,
                          "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
                         for path in self.program.parent.iterdir()]
                (self.project / "disc_verification.json").write_text(json.dumps(
                    {"passed": True, "checks": {"fixture": True}, "files": files}))
                if damage:
                    damage()

        # Executing build_original.py as a script places BOOT on sys.path.
        # runpy does not; keep this fixture independent of other test imports.
        with (mock.patch.object(sys, "path", [str(BOOT), *sys.path]),
              mock.patch.dict(builder["main"].__globals__, HERE=self.project, parse_args=lambda: args,
                              record_packed_assets=lambda project: None),
              mock.patch("subprocess.run", side_effect=run_process),
              mock.patch("console.build_overlay.build_overlay"), contextlib.redirect_stdout(io.StringIO())):
            builder["main"]()

    def test_post_install_loss_or_change_prevents_freeze_receipt(self):
        self.prepare()
        self.run_helper("install")
        for name in ("build/STREAMS.BIN", "build/streams.json", "build/streams_generated.h", "cd/STREAMS.BIN"):
            path = self.project / name
            original = path.read_bytes()
            for fault in ("missing", "same_size_change"):
                with self.subTest(name=name, fault=fault):
                    def damage():
                        if fault == "missing":
                            path.unlink()
                        else:
                            path.write_bytes(bytes([original[0] ^ 1]) + original[1:])
                    try:
                        with self.assertRaises((ValueError, FileNotFoundError)):
                            self.complete_host_build(damage)
                        report = json.loads((self.project / "build_report.json").read_bytes())
                        self.assertIs(report["completed"], False)
                        self.assertEqual(report["artifacts"], [])
                    finally:
                        path.write_bytes(original)

    def test_kernel_only_requires_the_stream_inputs_used_at_compile_time(self):
        self.prepare()
        self.complete_host_build(kernel_only=True)
        report = json.loads((self.project / "build_report.json").read_bytes())
        self.assertTrue(report["completed"] and report["kernel_only"])
        names = {r["name"] for r in report["artifacts"]}
        self.assertTrue({"build/STREAMS.BIN", "build/streams_generated.h", "build/streams.json"} <= names)
        self.assertNotIn("cd/STREAMS.BIN", names)
        path = self.build / "streams_generated.h"
        with self.assertRaises(ValueError):
            self.complete_host_build(lambda: path.write_bytes(path.read_bytes() + b" "), kernel_only=True)
        report = json.loads((self.project / "build_report.json").read_bytes())
        self.assertIs(report["completed"], False)
        self.assertEqual(report["artifacts"], [])

    def test_freeze_receipt_requires_all_four_checked_stream_outputs(self):
        self.prepare()
        self.run_helper("install")
        self.complete_host_build()
        report = json.loads((self.project / "build_report.json").read_bytes())
        self.assertIs(report["completed"], True)
        for name in ("build/STREAMS.BIN", "build/streams.json", "build/streams_generated.h", "cd/STREAMS.BIN",
                     "build/jo_core_boot.c", "build/jo_core_boot.o"):
            with self.subTest(name=name):
                data = (self.project / name).read_bytes()
                entries = [r for r in report["artifacts"] if r["name"] == name]
                self.assertEqual(entries, [{"name": name, "bytes": len(data),
                                            "sha256": hashlib.sha256(data).hexdigest()}])

    def test_packed_assets_use_raw_boot_unless_jolz_is_requested(self):
        self.prepare()
        self.run_helper("install")
        for boot_jolz in (True, False):
            with self.subTest(boot_jolz=boot_jolz):
                self.complete_host_build(boot_jolz=boot_jolz)
                report = json.loads((self.project / "build_report.json").read_bytes())
                payload = json.loads(self.manifest.read_bytes())
                self.assertTrue(report["completed"] and report["console_cd_compression_enabled"])
                self.assertIs(report["console_boot_jolz_enabled"], boot_jolz)
                commands = {Path(cmd[1]).name: cmd for cmd in report["commands"] if len(cmd) > 1}
                self.assertEqual("--jolz" in commands["boot_program.py"], boot_jolz)
                self.assertEqual(commands["prepare_streams.py"][2], "install")
                self.assertIn("pack_assets.py", commands)
                artifacts = {row["name"] for row in report["artifacts"]}
                self.assertTrue({"cd/PROGRAM.BIN", "cd/STREAMS.BIN"} <= artifacts)
                self.assertEqual("cd/BOOTPG.BIN" in artifacts, boot_jolz)
                self.assertEqual((self.program.parent / "BOOTPG.BIN").exists(), boot_jolz)
                self.assertEqual("boot_program_transport" in payload, boot_jolz)
                header = (self.project / "payload_generated.h").read_text()
                self.assertEqual("#define TWC_BOOT_PROGRAM_JOLZ 1" in header, boot_jolz)

    def test_corrupt_prepared_artifacts_cannot_publish(self):
        self.prepare()
        for name in ("STREAMS.BIN", "streams_generated.h", "streams.json"):
            with self.subTest(name=name):
                path = self.build / name
                data = path.read_bytes()
                path.write_bytes(data[:-4])
                self.run_helper("install", ok=False)
                self.assertFalse(self.target.exists())
                self.assertEqual(json.loads(self.manifest.read_bytes()), self.base)
                path.write_bytes(data)

    def test_native_tables_on_raw_and_compressed_profiles(self):
        self.prepare()
        self.run_helper("install")
        source = (BOOT / "adapters/twc_game_adapters.c").read_text()
        # Replace SH-2 MMIO/importer endpoints only. Compile the actual table
        # consumer, FNV loop, transport, and decoder without alternate logic.
        pieces = [function(source, name) for name in ("fnv", "load_table", "twc_load_acct_table", "twc_load_capa_table")]
        adapter = "\n".join(pieces).replace("0x00200000u", "stage").replace(
            "((void (*)(void *))0x0603fec0u)", "import_acct").replace(
            "((void (*)(void *))0x06040044u)", "import_capa")
        (self.project / "adapter.inc").write_text(adapter)
        for profile in (0, 1):
            exe = self.project / "test"
            subprocess.run(["cc", "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror",
                            f"-DTWC_CONSOLE_CD_COMPRESSION={profile}", "-I", str(self.project),
                            "-I", str(self.build), "-I", str(BOOT / "backend"), "-I", str(BOOT / "adapters"),
                            "-I", str(BOOT / "console"), str(BOOT / "console/tests/test_table_transport.c"),
                            *([str(BOOT / "console/transport.c"), str(BOOT / "console/lz_codec.c")] if profile else []),
                            "-o", str(exe)], check=True)
            run = subprocess.run([str(exe), str(self.program), str(self.target)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
