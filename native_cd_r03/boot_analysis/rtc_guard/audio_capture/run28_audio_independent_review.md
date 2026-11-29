# Run28: actual audio capture independently verified

**All 20 checks passed.** The WAV and the retained MOV contain exactly the same PCM samples. The source checkpoint, its complete emulator-state directory, BIN, analysis ISO, CUE and retail BIOS still match their recorded identities. This review performed no emulator execution, image rebuilding, state modification or Git operation.

## Observed recording

| Measurement | Independently observed value |
|---|---:|
| PCM format | Signed 16-bit, two channels, 44,100 Hz |
| Sample frames per channel | 72,102 |
| PCM bytes | 288,408 |
| Audio duration | 1.634965986 s |
| Counted video frames | 98 |
| WAV/MOV sample difference | 0 |
| WAV/MOV decoded PCM payload | Byte-for-byte identical |
| Nonzero samples per channel | 71,919 |
| Zero samples per channel | 183 |
| Minimum / maximum | −27,648 / 27,647 |
| Absolute peak | 27,648 |
| RMS per channel | 8,323.705053 |
| 100 ms windows containing nonzero PCM | 17 of 17, including the final partial window |
| Left/right sample relation | Identical throughout |

The WAV is little-endian PCM. The MOV contains `pcm_s16be`; ffmpeg converted only its sample endianness to signed little-endian PCM for comparison, without resampling or changing channel count. Both payloads have SHA-256:

```text
1966fc2fb07e0776edb842e81b6cb873cb22c96c1c4d38893cef31b9eb12b9b6
```

Container hashes:

```text
WAV 060343d8e274430a8389e2e797abb945879c0f1e45ef35b502f96fdf13637a45
MOV 3a7c1579ad82b162040e4649da23db00c715f7b5c905aeef7d2b60882f9814db
```

## Continuation and preservation

The source was `run28_video`. A fresh independent decode of both saved states shows native frames 14,610→14,708, matching all 98 video frames counted by ffprobe. Completed reads remain 89→89. Both captures retain report v4/208, active phase 5, error 0 and trap_slot 0. The entire initialized resident kernel is unchanged in both states and matches:

```text
37156de7313be88cc4c46a7cd00377aa17152ff4a026bb27f503efae3431bf41
```

The source autosave remains `e413760a327ee30065b1393f77d96440cbc1470d27ac971d8181232b201906a0`; the resulting autosave is `0ec0124f7b272505e9e4f11f9a0a3ac656160ee7f78c1c9bfd67cbafff429c24`. All seven files in the source emulator-state inventory match its before/after records. The CUE-referenced BIN remains `65a49777bb5012ba475318fac1f314c86d289f8469f52a9a380d7af95f5344cf`.

The log identifies Mednafen 1.32.1, a successfully opened SDL audio device with signed 16-bit stereo at 44,100 Hz, QuickTime audio at the same rate, and handled SIGINT shutdown. The receipt reports process exit 0. Wall time 2.215 s includes initialization/shutdown; the recorded emulated interval is approximately 1.635 s.

## What this establishes

This actual continuation generated sustained, varying nonzero PCM, preserved consistently in both recording formats. The signal is not an empty WAV, digital silence or a single startup click standing in for the whole interval.

Musical correctness was **not evaluated**. No listening comparison with the arcade original was performed, and the two identical channels do not establish stereo separation. The observed output extrema occur 573 and 406 times per channel; although no sample reaches the final 16-bit rails, that alone cannot establish the absence of earlier mixer saturation. This result covers only the captured scene and does not establish full-game audio or physical Saturn/MODE playback.

## Reproducibility

`review_real_capture.py` reads the existing recordings and source/resulting states, checks their hashes, decodes MOV PCM, recomputes measurements and verifies continuity directly. It does not import the capture utility's analyzer or its continuation-check function. It uses the project's bounded raw state parser for extracting work RAM.

```sh
python native_cd_r03/boot_analysis/rtc_guard/audio_capture/review_real_capture.py
```

The default recording paths are the actual retained `run28_audio` and `/dev/shm/twc_audio_ygsn40vr/capture.mov`; `--run`, `--movie`, `--build` and `--output` allow explicit alternate paths. The JSON report records evidence hashes, each check, per-channel measurements and state observations. Only the review report is written.
