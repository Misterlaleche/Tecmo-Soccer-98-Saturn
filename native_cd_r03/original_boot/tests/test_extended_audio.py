"""Regression tests for long PCM captures without a video recorder."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
import wave

BOOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("extended_capture", BOOT / "run_state_extended.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class ExtendedAudioTests(unittest.TestCase):
    def parse(self, extra=()):
        self.assertTrue(hasattr(runner, "parse_args"),
                        "Capture options must be validated before output mutation")
        return runner.parse_args(["game.cue", "--out-dir", "new-run", *extra])

    def test_audio_is_opt_in_and_default_stays_silent(self):
        args = self.parse()
        self.assertFalse(args.audio)
        cmd = runner.make_command(args, Path("game.cue"), Path("bios.bin"), Path("new-run"))
        self.assertEqual(cmd[cmd.index("-sound") + 1], "0")
        self.assertNotIn("-soundrecord", cmd)
        self.assertNotIn("-qtrecord", cmd)

    def test_long_audio_launch_records_pcm_without_movie(self):
        args = self.parse(["--audio", "--seconds", "180"])
        cmd = runner.make_command(args, Path("game.cue"), Path("bios.bin"), Path("new-run"))
        self.assertEqual(cmd[cmd.index("-sound") + 1], "1")
        self.assertEqual(cmd[cmd.index("-sound.rate") + 1], "44100")
        self.assertEqual(cmd[cmd.index("-soundrecord") + 1], "new-run/capture.wav")
        self.assertNotIn("-qtrecord", cmd)
        self.assertEqual(cmd[-1], "game.cue")

    def test_copied_config_cannot_redirect_states_into_an_older_capture(self):
        args = self.parse(["--audio"])
        cmd = runner.make_command(args, Path("game.cue"), Path("bios.bin"), Path("new-run"))
        for setting, folder in (("state", "mcs"), ("sav", "sav"),
                                ("savbackup", "b"), ("pgconfig", "pgconfig")):
            with self.subTest(setting=setting):
                self.assertIn("-filesys.path_" + setting, cmd)
                self.assertEqual(cmd[cmd.index("-filesys.path_" + setting) + 1],
                                 "new-run/emulator_state/" + folder)

    def test_output_inside_source_is_rejected(self):
        self.assertTrue(hasattr(runner, "validate_output_directory"))
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "source"
            source.mkdir()
            (source / "sentinel").write_bytes(b"keep")
            with self.assertRaises(ValueError):
                runner.validate_output_directory(source / "nested", source)
            self.assertEqual(list(source.iterdir()), [source / "sentinel"])

    def test_existing_output_is_rejected_for_fresh_and_resumed_capture(self):
        self.assertTrue(hasattr(runner, "validate_output_directory"))
        with tempfile.TemporaryDirectory() as temp:
            for source in (None, Path(temp) / "source"):
                with self.subTest(source=source), self.assertRaises(ValueError):
                    runner.validate_output_directory(Path(temp), source)

    def test_invalid_duration_fails_before_any_launch(self):
        for value in ("nan", "inf", "0", "181"):
            with self.subTest(value=value), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    self.parse(["--seconds", value])
                self.assertEqual(error.exception.code, 2)

    def test_neutral_capture_does_not_inherit_input_injection(self):
        self.assertTrue(hasattr(runner, "capture_environment"))
        original = {"PATH": "/bin", "LD_PRELOAD": "old.so", "SHARUN_ALLOW_LD_PRELOAD": "1",
                    "TWC_SDL_EVENT_SCRIPT": "old.events", "TWC_SDL_EVENT_LOG": "old.log"}
        env = runner.capture_environment(Path("run/emulator_state"), original)
        for key in ("LD_PRELOAD", "SHARUN_ALLOW_LD_PRELOAD", "TWC_SDL_EVENT_SCRIPT", "TWC_SDL_EVENT_LOG"):
            self.assertNotIn(key, env)
        self.assertEqual(env["PATH"], "/bin")
        self.assertEqual(env["MEDNAFEN_HOME"], "run/emulator_state")
        self.assertEqual(original["LD_PRELOAD"], "old.so")

    def test_audio_parse_failure_preserves_execution_receipt(self):
        self.assertTrue(hasattr(runner, "finish_audio_receipt"))
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            (out / "capture.wav").write_bytes(b"incomplete recording")
            report = {"exit_code": 0, "autosaves": [{"sha256": "known-state"}],
                      "inputs_unchanged_during_run": True}
            valid = runner.finish_audio_receipt(out, report, enabled=True, seconds=2)
            self.assertFalse(valid)
            stored = json.loads((out / "run.json").read_text())
            self.assertEqual(stored["autosaves"][0]["sha256"], "known-state")
            self.assertFalse(stored["audio_recording_validated"])
            self.assertIn("audio_analysis_error", stored)

    def test_silence_is_recorded_without_claiming_soundtrack_correctness(self):
        self.assertTrue(hasattr(runner, "finish_audio_receipt"))
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            with wave.open(str(out / "capture.wav"), "wb") as writer:
                writer.setnchannels(2)
                writer.setsampwidth(2)
                writer.setframerate(44100)
                writer.writeframes(b"\0" * 176400)
            report = {"exit_code": 0, "autosaves": [{"sha256": "state"}],
                      "inputs_unchanged_during_run": True}
            self.assertTrue(runner.finish_audio_receipt(out, report, enabled=True, seconds=2))
            self.assertEqual(report["audio"]["signal_classification"], "digital_silence")
            self.assertFalse(report["audio"]["musical_correctness_evaluated"])

    def test_audio_does_not_pass_failed_or_unverified_execution(self):
        self.assertTrue(hasattr(runner, "finish_audio_receipt"))
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            with wave.open(str(out / "capture.wav"), "wb") as writer:
                writer.setnchannels(2); writer.setsampwidth(2); writer.setframerate(44100)
                writer.writeframes(struct.pack("<hhhh", 1, -1, 2, -2) * 22050)
            for extra in ({"exit_code": 1}, {"inputs_unchanged_during_run": False},
                          {"resume_requested": True, "resume_verified": False}, {"autosaves": []},
                          {"input_injection": {"validated": False}}):
                with self.subTest(extra=extra):
                    report = {"exit_code": 0, "autosaves": [{"sha256": "state"}],
                              "inputs_unchanged_during_run": True, **extra}
                    self.assertFalse(runner.finish_audio_receipt(out, report, enabled=True, seconds=2))
                    self.assertFalse(report["audio_recording_validated"])

    def test_emulated_audio_duration_may_exceed_host_wall_duration(self):
        self.assertTrue(hasattr(runner, "finish_audio_receipt"))
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            with wave.open(str(out / "capture.wav"), "wb") as writer:
                writer.setnchannels(2); writer.setsampwidth(2); writer.setframerate(44100)
                writer.writeframes(b"\0" * 176400 * 5)
            report = {"exit_code": 0, "autosaves": [{"sha256": "state"}],
                      "inputs_unchanged_during_run": True}
            self.assertTrue(runner.finish_audio_receipt(out, report, enabled=True, seconds=1))
            self.assertEqual(report["audio"]["duration_seconds"], 5)

    def test_oversized_declared_pcm_is_rejected_before_loading_it(self):
        self.assertTrue(hasattr(runner, "finish_audio_receipt"))
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            wav = out / "capture.wav"
            with wave.open(str(wav), "wb") as writer:
                writer.setnchannels(2); writer.setsampwidth(2); writer.setframerate(44100)
                writer.writeframes(b"\0" * 4)
            data = bytearray(wav.read_bytes())
            claimed = 128 * 1024 * 1024 + 4
            struct.pack_into("<I", data, 4, claimed + 36)
            struct.pack_into("<I", data, 40, claimed)
            wav.write_bytes(data)
            report = {"exit_code": 0, "autosaves": [{"sha256": "state"}],
                      "inputs_unchanged_during_run": True}
            self.assertFalse(runner.finish_audio_receipt(out, report, enabled=True, seconds=180))
            self.assertIn("audio_analysis_error", report)


if __name__ == "__main__":
    unittest.main()
