#!/usr/bin/env python3
"""Host-only capture tests. All PCM/state/process fixtures are synthetic.

These tests never launch Mednafen and are not evidence of game sound.
"""
import importlib.util
import contextlib
import io
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

TOOLS = Path(__file__).resolve().parent
TARGET = TOOLS / "capture_audio_resume.py"
sys.path.insert(0, str(TOOLS))


class AudioCaptureTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(TARGET.is_file(), "The separate audio capture utility is not implemented")
        spec = importlib.util.spec_from_file_location("twc_audio_capture_tested", TARGET)
        self.tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.tool)
        self.temp = tempfile.TemporaryDirectory(prefix="twc_audio_host_test_")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def wav(self, frames, rate=44100, channels=2, width=2):
        path = self.root / "synthetic.wav"
        with wave.open(str(path), "wb") as f:
            f.setparams((channels, width, rate, 0, "NONE", "not compressed"))
            f.writeframes(frames)
        return path

    def test_stereo_pcm_statistics_are_separate_and_exact(self):
        path = self.wav(struct.pack("<8h", 0, 100, 1000, 100, -1000, 100, 0, 100))
        result = self.tool.inspect_wav(path)
        self.assertTrue(result["format_valid"])
        self.assertEqual(result["sample_frames"], 4)
        self.assertEqual(result["pcm_bytes"], 16)
        left, right = result["channels_statistics"]
        self.assertEqual((left["minimum"], left["maximum"], left["nonzero_samples"]), (-1000, 1000, 2))
        self.assertAlmostEqual(left["rms"], math.sqrt(500000))
        self.assertEqual(right["mean"], 100)
        self.assertEqual(right["rms_ac"], 0)
        self.assertEqual(result["signal_classification"], "varying_pcm")
        self.assertFalse(result["musical_correctness_evaluated"])

    def test_silence_is_recorded_as_silence(self):
        result = self.tool.inspect_wav(self.wav(bytes(40)))
        self.assertTrue(result["format_valid"])
        self.assertEqual(result["signal_classification"], "digital_silence")
        self.assertFalse(result["nonzero_pcm_detected"])

    def test_nonzero_dc_is_not_labeled_varying_audio(self):
        result = self.tool.inspect_wav(self.wav(struct.pack("<8h", *([200] * 8))))
        self.assertEqual(result["signal_classification"], "constant_nonzero")
        self.assertTrue(result["nonzero_pcm_detected"])
        self.assertEqual(result["channels_statistics"][0]["rms_ac"], 0)

    def test_negative_full_scale_peak_does_not_overflow(self):
        result = self.tool.inspect_wav(self.wav(struct.pack("<4h", -32768, 32767, 0, 0)))
        self.assertEqual(result["channels_statistics"][0]["peak_absolute"], 32768)
        self.assertEqual(result["channels_statistics"][0]["full_scale_samples"], 1)

    def test_one_sample_wav_cannot_validate_a_complete_mov(self):
        compare = getattr(self.tool, "verify_audio_duration", None)
        self.assertIsNotNone(compare, "WAV/MOV duration concordance is not implemented")
        mismatch = compare({"sample_frames": 1}, {"audio_sample_frames": 44100})
        self.assertFalse(mismatch["verified"])
        self.assertEqual(mismatch["sample_delta"], -44099)
        self.assertTrue(compare({"sample_frames": 44100}, {"audio_sample_frames": 44100})["verified"])
        self.assertTrue(compare({"sample_frames": 44835}, {"audio_sample_frames": 44100})["verified"])
        self.assertFalse(compare({"sample_frames": 44836}, {"audio_sample_frames": 44100})["verified"])

    def test_real_ffprobe_reads_synthetic_mov_pcm_duration(self):
        wav_path = self.wav(bytes(4410 * 4))
        movie = self.root / "synthetic-black-silent-fixture.mov"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                        "color=c=black:s=16x16:r=60:d=0.1", "-i", str(wav_path),
                        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "png", "-threads", "1",
                        "-c:a", "pcm_s16be", "-y", str(movie)], check=True, timeout=20)
        metadata = self.tool.probe_movie(movie)
        self.assertEqual(metadata["video_frames"], 6)
        self.assertTrue(metadata["has_audio"])
        self.assertEqual(metadata["audio_sample_frames"], 4410)
        concordance = self.tool.verify_audio_duration(self.tool.inspect_wav(wav_path), metadata)
        self.assertTrue(concordance["verified"])
        self.assertEqual(concordance["sample_delta"], 0)

    def test_empty_pcm_and_wrong_format_are_rejected(self):
        for data, rate, channels, width in [(b"", 44100, 2, 2), (bytes(40), 48000, 2, 2),
                                             (bytes(40), 44100, 1, 2), (bytes(40), 44100, 2, 1)]:
            with self.subTest(rate=rate, channels=channels, width=width, size=len(data)):
                with self.assertRaises(ValueError):
                    self.tool.inspect_wav(self.wav(data, rate, channels, width))

    def test_truncated_declared_pcm_is_rejected(self):
        path = self.wav(bytes(80))
        path.write_bytes(path.read_bytes()[:-4])
        with self.assertRaises(ValueError):
            self.tool.inspect_wav(path)

    def test_command_enables_sdl_audio_and_both_real_recorders(self):
        paths = [self.root / n for n in ("AppRun", "bios.bin", "game.cue", "capture.wav", "capture.mov")]
        command = self.tool.make_command(*paths)
        options = dict(zip(command[1:-1:2], command[2:-1:2]))
        self.assertEqual(command[-1], str(paths[2]))
        self.assertEqual(options["-sound"], "1")
        self.assertEqual(options["-sound.driver"], "sdl")
        self.assertEqual(options["-sound.rate"], "44100")
        self.assertEqual(options["-soundrecord"], str(paths[3]))
        self.assertEqual(options["-qtrecord"], str(paths[4]))
        self.assertEqual(options["-autosave"], "1")
        self.assertNotIn("-an", command)

    def test_duration_limits_fail_before_creating_output(self):
        for value in ("0.9", "5.1", "nan", "inf"):
            with self.subTest(value=value), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                self.tool.parse_args(["source", "game.cue", "--out-dir", "new", "--seconds", value])

    def source_fixture(self):
        source = self.root / "source"
        mcs = source / "emulator_state/mcs"
        mcs.mkdir(parents=True)
        (source / "emulator_state/mednafen.cfg").write_text("sound 0\n")
        state = mcs / "game.synthetic.mca"
        state.write_bytes(b"synthetic mature state - not a real emulator checkpoint")
        bios, image, cue = (self.root / x for x in ("bios.bin", "game.bin", "game.cue"))
        bios.write_bytes(b"synthetic bios")
        image.write_bytes(b"synthetic disc")
        cue.write_text('FILE "game.bin" BINARY\n TRACK 01 MODE1/2352\n INDEX 01 00:00:00\n')
        prior = dict(exit_code=0, inputs_unchanged_during_run=True,
                     cue_sha256=self.tool.base.digest(cue), bios_sha256=self.tool.base.digest(bios),
                     input_images_before_run=self.tool.base.disc_inputs(cue),
                     autosaves=[dict(path=str(state), sha256=self.tool.base.digest(state))])
        (source / "run.json").write_text(json.dumps(prior))
        executable = self.root / "fake-emulator-never-executed"
        executable.write_text("not an executable")
        return source, state, bios, cue, executable

    def test_source_identity_mismatch_never_starts_process(self):
        source, state, bios, cue, executable = self.source_fixture()
        bios.write_bytes(b"changed")
        args = self.tool.parse_args([str(source), str(cue), "--out-dir", str(self.root / "out"),
                                    "--bios", str(bios), "--mednafen", str(executable)])
        with patch.object(self.tool.subprocess, "Popen") as launch:
            with self.assertRaises(ValueError):
                self.tool.run_capture(args)
            launch.assert_not_called()
        self.assertFalse((self.root / "out").exists())

    def test_receipt_survives_pcm_failure_and_source_is_unchanged(self):
        source, state, bios, cue, executable = self.source_fixture()
        original = state.read_bytes()
        out = self.root / "out"
        args = self.tool.parse_args([str(source), str(cue), "--out-dir", str(out),
                                    "--bios", str(bios), "--mednafen", str(executable),
                                    "--movie-dir", str(self.root)])
        tool = self.tool
        captured = {}

        class FakeProcess:
            returncode = 0
            def __init__(self, command, **kwargs):
                captured["argv"], captured["env"] = command, kwargs["env"]
                copied = Path(kwargs["env"]["MEDNAFEN_HOME"]) / "mcs" / state.name
                copied.write_bytes(b"synthetic continued state")
                Path(command[command.index("-qtrecord") + 1]).write_bytes(b"synthetic movie")
                Path(command[command.index("-soundrecord") + 1]).write_bytes(b"invalid WAV fixture")
            def wait(self, timeout):
                return 0

        def failing_analysis(path):
            receipt = json.loads((out / "run.json").read_text())
            self.assertFalse(receipt["analysis_finalized"])
            self.assertEqual(receipt["exit_code"], 0)
            raise ValueError("synthetic PCM decode failure")

        with patch.object(tool.subprocess, "Popen", FakeProcess), \
             patch.object(tool, "inspect_wav", failing_analysis), \
             patch.object(tool, "probe_movie", return_value={"video_frames": 4, "has_audio": True}), \
             patch.object(tool.base, "verify_resume", return_value={"verified": True}), \
             patch.dict(tool.os.environ, {"LD_PRELOAD": "synthetic-forbidden-injection",
                                         "TWC_SDL_EVENT_SCRIPT": "synthetic-forbidden-schedule"}):
            report = tool.run_capture(args)
        self.assertFalse(report["capture_validated"])
        self.assertIn("synthetic PCM decode failure", report["audio_analysis_error"])
        self.assertTrue(report["analysis_finalized"])
        self.assertTrue(report["original_autosave_unchanged"])
        self.assertEqual(state.read_bytes(), original)
        self.assertEqual((source / "emulator_state/mednafen.cfg").read_text(), "sound 0\n")
        self.assertEqual(captured["env"]["SDL_AUDIODRIVER"], "dummy")
        self.assertNotEqual(captured["env"]["MEDNAFEN_HOME"], str(source / "emulator_state"))
        self.assertNotIn("LD_PRELOAD", captured["env"])
        self.assertNotIn("TWC_SDL_EVENT_SCRIPT", captured["env"])


if __name__ == "__main__":
    unittest.main()
