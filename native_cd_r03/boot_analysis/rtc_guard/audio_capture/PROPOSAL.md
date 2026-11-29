# Capturing actual Mednafen 1.32.1 audio from a copied checkpoint

## Result and scope

Mednafen 1.32.1 already supports `-soundrecord FILE.wav` and QuickTime recording with both video and audio. A short continuation can request both outputs while SDL sends host playback to its dummy driver. The recorder receives the emulated PCM before the host audio sink; it does not record an operating-system microphone or loopback device.

This is a source-backed capture proposal, not an audio test result. No game emulator process was launched, no game image or saved state was changed, and `tools/capture_resume.py` was not edited during this review.

## Exact source identity

Official archive: <https://mednafen.github.io/releases/files/mednafen-1.32.1.tar.xz>

- Size: 3,571,236 bytes.
- SHA-256: `de7eb94ab66212ae7758376524368a8ab208234b33796625ca630547dbc83832`.
- Only the relevant source files were extracted. `source_provenance.json` records their individual identities. `reference/COPYING` preserves the upstream license; each source file retains its own license notice.
- Official user documentation: <https://mednafen.github.io/documentation/>. The retrieved page identifies itself as documentation for version 1.32.1 and documents both recording switches.
- The already retained `../../input_injection/reference/main.cpp` is the same version's driver entry point, SHA-256 `08dca8eba533daae7a67fb1b49b83dcb7e0b215e9411f30eac9860c32591b8e0`.

## Why the existing videos have no recoverable soundtrack

`capture_resume.py` currently invokes `-sound 0`. In `src/drivers/sound.cpp`, `SoundRate` initially equals zero; `Sound_Init()` supplies the output buffer and sets a nonzero rate only after successfully opening an audio driver. In `src/drivers/main.cpp:1128–1167`, that initialization is conditional on `sound`, and the recorder is started using `Sound_GetRate()`.

`src/qtrecord.cpp:1064–1071` creates the audio track only when both rate and channel count are nonzero. Therefore the current capture command creates a movie without an audio track. Independently, the MP4 conversion in `capture_resume.py` includes `-an`, which would discard an audio track even if the MOV had one. That script also deletes the source MOV after a successful conversion. Its present metadata query does not inspect audio sample rate or channels.

An old silent MOV/MP4 cannot supply the PCM that was discarded. The saved Saturn sound state can support a new continuation instead.

## Source-backed effect of enabling audio for a continuation

The Saturn core continues to run the sound hardware with host output disabled:

- `src/ss/ss.cpp:529` unconditionally installs `SOUND_Update` as the sound event handler.
- `src/ss/sound.cpp:257–316` advances the M68K and calls `SCSP.RunSample()` according to emulated timestamps, independent of the host output rate.
- With rate zero, `SOUND_FlushOutput()` takes its final branch, clears the temporary output count and returns zero samples. It does not stop the sound CPU or SCSP.
- `src/ss/ss.cpp:2186` calls `SOUND_StateAction()`; `src/ss/sound.cpp:396–417` saves/restores the sound timing, M68K and SCSP state.
- `src/drivers/main.cpp:1132–1167` initializes the host sound driver, then loads the copied autosave, and only then opens the audio/video recorders.

This supports enabling host audio while restoring the same emulated machine checkpoint. It does **not** reconstruct earlier audio, preserve an earlier host output queue or promise a byte-identical soundtrack to a continuously sound-enabled run. The temporary output buffer and resampler history are not among `SOUND_StateAction()`'s saved fields. Host pacing can also differ once an audio driver is active.

For the first capture, request **44,100 Hz**. This matches the SCSP output path used by this version: `SOUND_FlushOutput()` copies the stereo samples directly at that rate. A requested 48,000 Hz is also supported, but `SOUND_StartFrame()` then creates a Speex output resampler. Record the actual opened rate from the log and output metadata; do not assume the request was honored.

## Minimal proposed run

Use the same verified BIN/CUE, retail BIOS and mature checkpoint as the corresponding visual test. Copy the checkpoint's `mcs`, `sav`, `pgconfig`, `mednafen.cfg` and `ss.cfg` into a **new** `MEDNAFEN_HOME`, exactly as the existing capture utility does. Keep source checkpoint and input hashes before and after. Do not reuse or edit the original emulator-state directory.

Keep the established region/cart/video options, but use this argument fragment in a separately authorized short capture:

```text
-sound 1
-sound.driver sdl
-sound.device default
-sound.rate 44100
-sound.volume 100
-ss.forcemono 0
-soundrecord /NEW_OUTPUT/capture.wav
-qtrecord.vcodec cscd
-qtrecord /TEMP_OUTPUT/capture.mov
```

Environment:

```text
MEDNAFEN_HOME=/NEW_OUTPUT/emulator_state
SDL_VIDEODRIVER=dummy
SDL_AUDIODRIVER=dummy
```

Set `sound.driver` explicitly: SDL's dummy environment variable does not select Mednafen's sound backend when Mednafen is still using the Linux default backend. `src/sexyal/drivers/sdl.cpp:305–373` initializes SDL audio, calls `SDL_OpenAudio`, and adopts the obtained format/rate. The actual AppImage must successfully provide this backend; source support alone does not establish a successful device open in this environment.

Start with a neutral 2–5 second continuation from visible gameplay, without injecting inputs. Stop through the existing graceful SIGINT path so both writers finalize. Retain the original MOV and WAV until their headers, audio data and continuation evidence are verified. `WAVRecord::Finish()` updates the RIFF/data lengths at normal close; an interrupted process can leave incomplete headers.

The sound driver can fail to open without making `LoadGame` fail immediately. A movie existing, a WAV existing, or a zero process exit code is therefore insufficient audio evidence. In particular, the WAV constructor itself accepts rate zero and writes a header even if no PCM is ever produced.

## Validation and interpretation

1. **Identity and continuation:** retain the existing input/kernel/report/continuation checks. Verify the source checkpoint and game images stayed unchanged. A different host sound setting must be explicit in the new run metadata.
2. **Initialization:** require a log showing a successfully opened SDL device, positive output rate and two channels; reject `Sound: Disabled` or sound-device errors.
3. **Container and sample data:** use `ffprobe` on both files. Expect WAV `pcm_s16le`, two channels, requested/obtained rate, positive sample count; MOV uses signed 16-bit big-endian PCM (`twos`/normally reported as `pcm_s16be`) and should have an audio stream. The Saturn module declares two sound channels.
4. **Actual content:** calculate, separately for each channel, sample count, minimum, maximum, mean, RMS, RMS after subtracting the mean, zero count and full-scale count. Zero samples mean no recording; all-zero samples mean digital silence for this interval; a nonzero constant is DC, not evidence of music. Nonzero varying PCM establishes sound output, but still requires listening to distinguish music, effects, noise or corruption. Inspect short windows so an isolated startup click does not stand in for sustained audio.
5. **Duration:** compare PCM duration (`sample_frames / actual_rate`) with recorded emulation/video duration, not only the wall-clock timeout. A slower run can record less emulated time than its process duration. Allow a small first/last frame boundary difference and report it rather than forcing equal durations.
6. **Recorder cross-check:** with normal speed, volume 100 and `ss.forcemono=0`, decode the MOV audio to signed little-endian 16-bit PCM and compare its sample count/data against the WAV PCM. Both record the same emulated stream; WAV writes little-endian and MOV writes big-endian. Any mismatch needs explanation before claiming a matching soundtrack. Use the WAV and retained MOV as evidence, and a compressed MP4 only as a presentation copy.
7. **Scope:** a successful capture establishes emulator output for that continued scene. It does not establish physical Saturn/MODE audio, a complete match's sound coverage, or correctness of every sound command.

Useful inspection commands, to run only after the new capture exists:

```sh
ffprobe -v error -show_entries format=duration:stream=codec_type,codec_name,sample_rate,channels,bits_per_sample,duration,nb_frames -of json capture.mov
ffprobe -v error -show_entries format=duration:stream=codec_type,codec_name,sample_rate,channels,bits_per_sample,duration -of json capture.wav
ffmpeg -v error -i capture.mov -map 0:a:0 -c:a pcm_s16le mov_audio.wav
```

For a reviewable video with sound, the existing conversion would need a separately reviewed adjustment: remove `-an`, explicitly map video and audio, and encode the presentation audio (for example AAC). Preserve the original PCM artifact; a lossy presentation track is not the identity check. No such utility adjustment was made here.

## Recording path references

| Finding | Exact source location |
|---|---|
| WAV command and QT command | `src/drivers/main.cpp:906–907` |
| Host initialization precedes autosave restore and recorders | `src/drivers/main.cpp:1128–1167` |
| Nonzero rate/buffer requires successful audio initialization | `src/drivers/sound.cpp:227–355` |
| WAV receives PCM before host volume/fast-forward processing | `src/mednafen.cpp:1688–1756` |
| Recording requests unmodified volume/speed input | `src/mednafen.cpp:1921–1931` |
| WAV PCM16 little-endian writer/finalization | `src/sound/WAVRecord.cpp:28–112` |
| QT PCM16 big-endian samples and audio track | `src/qtrecord.cpp:462–535,667–687,1064–1071` |
| SCSP runs independently of host output rate | `src/ss/sound.cpp:257–316` |
| Output direct-copy/resampling/discard branches | `src/ss/sound.cpp:318–394` |
| Sound hardware state serialization | `src/ss/sound.cpp:396–417` |
