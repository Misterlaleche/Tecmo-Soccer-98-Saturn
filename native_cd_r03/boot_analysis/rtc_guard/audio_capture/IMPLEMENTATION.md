# Separate audio continuation utility

`native_cd_r03/tools/capture_audio_resume.py` implements the subsequently authorized capture step. The existing `capture_resume.py`, game image, resident code and saved states were not edited. The implementation has been exercised with synthetic host fixtures only; the first actual game capture belongs to the root runner.

## Invocation

```sh
python native_cd_r03/tools/capture_audio_resume.py SOURCE_RUN ORIGINAL_BOOT/game.cue \
  --out-dir NEW_AUDIO_RUN --seconds 2 --movie-dir /tmp --keep-movie
```

The BIOS and Mednafen paths default to the same workspace locations as `capture_resume.py`; `--bios` and `--mednafen` can override them. The source run must carry its verified `run.json`, emulator-state directory and exactly one matching autosave. The CUE basename, BIOS and disc-image identities must match that source run. Use a new output directory outside the source run.

The tool copies the source state/configuration, overrides sound output to SDL/44,100 Hz/stereo, directs SDL to its dummy sink, and records a WAV and temporary MOV. It explicitly confines save-state/save-game paths to the copied directory. An inherited event-injection preload/schedule is removed for this neutral diagnostic.

The process window is finite and limited to 1–5 seconds. On expiry it requests graceful SIGINT shutdown, with bounded termination/kill fallbacks. `run.json` is written before launch and again after execution **before** WAV parsing, `ffprobe`, or state decoding. This keeps the execution receipt available if those later steps fail.

The temporary MOV supplies actual counted video frames to the existing `capture_resume.verify_resume()` routine. The tool therefore retains the mature-checkpoint/fresh-boot exclusion, kernel identity, report identity and continuing frame/read checks instead of treating a requested resume as evidence. With `--keep-movie` the raw MOV remains at its recorded `/tmp/twc_audio_*` path. Without that option it is removed only after the capture validates; the WAV is always retained. There is no MP4 conversion or input injection.

## Results

- `capture_validated` requires successful process exit, unchanged disc/BIOS/source state, verified continuation, valid nonempty PCM16 stereo at 44,100 Hz, an audio-bearing MOV with the same PCM format/rate/channels, and concordant PCM duration.
- The MOV sample duration is calculated exactly from `duration_ts * time_base * 44100` using rational arithmetic. `audio_duration_concordance` records both sample counts and their difference. The explicit permitted difference is 735 samples (1/60 second), not a claim about the exact Saturn frame rate; a normal matched capture is expected to have difference zero. A one-sample WAV alongside a complete one-second MOV is rejected.
- A **silent recording can validate operationally**. Read `audio.nonzero_pcm_detected` and `audio.signal_classification` separately. Values are `digital_silence`, `constant_nonzero`, or `varying_pcm`.
- WAV measurements include sample frames, duration, PCM SHA-256, each channel's sample/zero/nonzero counts, min/max, absolute and normalized peak, mean, RMS, RMS after subtracting the mean, full-scale counts, and nonzero 100 ms windows.
- The tool rejects empty, truncated, wrong-rate, non-stereo or non-PCM16 WAV output. An analysis failure preserves the initial execution evidence and returns failure.
- PCM activity is not labeled correct music, voices or effects; `musical_correctness_evaluated` is false. Listening and comparison remain separate tasks.

The utility does not prove that the WAV and MOV sample payloads are byte-identical; the cross-recorder conversion/comparison in `PROPOSAL.md` is an optional later check. It does not claim deterministic equivalence to a continuously sound-enabled run or physical Saturn audio.

## Host verification

```sh
python native_cd_r03/tools/test_capture_audio_resume.py
python native_cd_r03/tools/capture_audio_resume.py --help
```

The suite uses deliberately synthetic WAVs, a synthetic source receipt/state and a simulated process. It never invokes Mednafen. Cases cover exact channel statistics, silence/DC distinction, signed full-scale handling, invalid/truncated PCM, audio argv, finite duration boundaries, refusal before launch on source identity mismatch, copied-state isolation, inherited-injection removal and receipt durability when audio analysis fails. A separate real ffmpeg/ffprobe test creates only a small synthetic black/silent MOV: six video frames and 4,410 PCM frames are counted, with exact zero WAV/MOV sample difference. The existing real continuation decoder is reused; it is stubbed only in the synthetic orchestration test because those fixture bytes are explicitly not emulator states.

The initial targeted test failed because the separate utility did not yet exist. Independent review then identified the missing WAV/MOV duration gate; its targeted test failed before that gate was implemented. After both changes, all twelve host tests and the CLI help invocation passed. `implementation_verification.json` records the exact source/test hashes and the final host result. This is implementation evidence, not game audio evidence.
