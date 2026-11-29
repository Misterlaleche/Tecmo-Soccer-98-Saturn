# AAC preview: the two-sample endpoint difference is explained

**The existing presentation MP4 passes all 13 bounded checks. No recoding is needed for this timing finding.** Its audio endpoint is reported as 72,104 ticks at 44,100 Hz, while the source PCM contains exactly 72,102 sample frames. The difference is **2 samples = 45.351473923 microseconds**.

This is a separate review of the H.264/AAC presentation copy. The original WAV/MOV review remains **20/20**, with its JSON hash unchanged. Their exact PCM identity has not been weakened or replaced with a tolerance.

## Container evidence

The actual MP4 is:

```text
deliverables/TecmoWorldCup98_R03_Partido_Audio_20261129.mp4
SHA256 95ccd0df2d9be2e1030d361f7721a8407fffedb9c899f0189f41ec6112ee28f7
```

It contains 98 decoded H.264 frames at 640×480, plus AAC-LC stereo at 44,100 Hz. The observed average AAC bitrate is 192,470 bit/s. No audio/video was re-encoded or remuxed during this review.

| Source of timing | Actual value | Meaning |
|---|---:|---|
| Original WAV/MOV PCM | 72,102 samples | Exact original captured sample count |
| MP4 movie header `mvhd` | Timescale 1,000; duration 1,635 | Movie duration represented in milliseconds |
| AAC edit list `elst` | Duration 1,635; media start 1,024; rate 1 | Start after encoder priming; duration uses the movie timescale |
| AAC media header `mdhd` | Timescale 44,100; duration 73,126 | Media timeline before subtracting the initial edit |
| AAC timing table `stts` | 71×1,024 + 1×422 = 73,126 | Encoded packet timing recorded in the file |
| Media duration after priming | 73,126 − 1,024 = **72,102** | Exactly retains the source media duration |
| Edit duration in audio ticks | 1,635 / 1,000 × 44,100 = **72,103.5** | Fraction introduced by the millisecond movie timescale |
| ffprobe presentation endpoint | **72,104** | The observed rounded integer endpoint |

These independently parsed atoms account for the reported two-sample excess. The final demuxed AAC packet starts at 71,680 and reports duration 424, while its stored `stts` entry is 422. The initial packet has timestamp −1,024 and `skip_samples=1024` side data. The distinction is between the stored media timeline and the rounded presentation edit, not evidence that the original recording acquired two extra PCM samples.

The video track lasts 98,098 / 60,000 = 1.634966667 seconds. This differs from the source PCM duration by approximately **0.680272 microseconds**. Both differences are recorded explicitly in the receipt rather than asserted equal.

## AAC is a presentation copy

A raw ffmpeg decode of this AAC track emits 72,704 sample frames: 71 complete blocks of 1,024 samples after initial priming. That is 602 frames more than the source PCM because the final decoded block extends beyond its intended endpoint. Its decoded values also differ from the original PCM over the common interval. Neither the untrimmed decoded length nor its hash should be used as an exact-source comparison for this lossy presentation format.

The AAC preview therefore makes **no byte-for-byte PCM equality claim**. Exact preservation belongs to the unchanged WAV and original PCM-bearing MOV. No listening comparison or claim about musical correctness was added.

## Validation rule and optional future setting

The original assertion requiring at most one sample of difference is inappropriate for this particular presentation container. For this already generated file, the receipt verifies the exact observed values and the stored media/edit relationship, including the **+2-sample presentation difference**. This is not a general relaxation of the original recording's checks.

For any future export where integral representation of both current track timescales is useful, an MP4 movie timescale of **8,820,000** is the least common multiple of 44,100 and 60,000. The installed FFmpeg MP4 muxer exposes `-movie_timescale`, whose default is 1,000; `-video_track_timescale` is a separate option. A future `-movie_timescale 8820000` can represent both track timing grids without this millisecond edit quantization. That mathematical representability does not make AAC lossless or eliminate decoder block padding, and a new export would still need inspection. No new export was made or requested here.

## Saved verification

- `review_aac_preview.py`: reproducible, read-only inspection of MP4 atoms, stream/packet metadata, decoded audio length and preserved source hashes.
- `run28_aac_preview_review.json`: all 13 checks, actual hashes, exact rational timing, packet details and the separate preview scope.

The script writes only its requested review report. It leaves the original recording files, preview MP4, approved 20/20 review, game image and emulator states untouched.
