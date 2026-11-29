"""A persistence check must boot anew and copy no CPU/game state or old config."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

BOOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("backup_capture", BOOT / "run_state_extended.py")
RUN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUN)


class ColdBackup(unittest.TestCase):
    def test_resume_and_cold_backup_are_mutually_exclusive(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            RUN.parse_args(["game.cue", "--out-dir", "out", "--resume-run", "old",
                            "--backup-from", "old"])

    def test_only_internal_backup_is_selected_even_if_full_state_exists(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cue, bios = root/"game.cue", root/"bios.bin"
            cue.write_bytes(b"cue"); bios.write_bytes(b"bios")
            source = root/"old"
            state = source/"emulator_state"
            for name in ("sav", "mcs"):
                (state/name).mkdir(parents=True)
            (state/"mcs/game.hash.mca").write_bytes(b"must not copy CPU state")
            (state/"mednafen.cfg").write_bytes(b"must not copy absolute path overrides")
            (state/"sav/game.hash.bkr").write_bytes(bytes(32768))
            (state/"sav/game.hash.smpc").write_bytes(b"old clock")
            images = [{"cue_type": "BINARY", "bytes": 10, "sha256": "disc"}]
            report = dict(inputs_unchanged_during_run=True, exit_code=0,
                cue_sha256=RUN.digest(cue), bios_sha256=RUN.digest(bios),
                input_images_before_run=images)
            (source/"run.json").write_text(json.dumps(report))
            record = RUN.backup_inputs(source, cue, bios, images)
            paths = [row["relative_path"] for row in record["copied_persistent_files"]]
            self.assertEqual(paths, ["sav/game.hash.bkr"])
            self.assertNotIn("source_autosave_path", record)
            with self.assertRaises(ValueError):
                RUN.backup_inputs(source,cue,bios,[{**images[0],"sha256":"different-disc"}])
            (state/"sav/game.hash.bkr").write_bytes(b"truncated")
            with self.assertRaises(ValueError):
                RUN.backup_inputs(source, cue, bios, images)


if __name__ == "__main__":
    unittest.main()
