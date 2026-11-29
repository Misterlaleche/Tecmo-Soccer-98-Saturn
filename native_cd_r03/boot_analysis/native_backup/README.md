# Bounded native score and statistics storage

This is a build-ready, volatile home-console adapter for the next observed
original-game dependency: slot `063c`, called at `06004a9a` with return address
`06004a9e` in the parent's original_boot run 03 capture. Its purpose is to let
the real game validate an empty score block, execute its own default initializer,
and subsequently read/write that block through its existing BIOS interface.

No physical Saturn backup memory, arcade EEPROM, cartridge address or BIOS ROM
is read or written by this component. An address such as `20180100` is an opaque
token resolved against caller-owned memory. These services do not provide a
complete ST-V backup implementation, and wider accesses fail visibly.

## Source evidence

The contracts were derived from the supplied Japan ST-V BIOS `epr-20091.ic8`
(raw SHA-256 `ac778ec04aaa4df296d30743536da3de31281f8ae5c94d7be433dcc84e25d85b`)
after swapping adjacent bytes in each 16-bit word, and from the hash-verified game
program `epr20819.24` (SHA-1 `f66cc955181720661a0334fe67fa5750ddf9758b`).
`source_provenance.json` records the CPU-order range hashes and exact file
identities. This document's BIOS addresses refer to CPU-order ROM offsets;
game offsets become runtime PCs by adding `06000000`. Addresses, offsets and
command identifiers below are hexadecimal; ordinary counts and byte sizes are
decimal.

| Service | Observed source | Native contract |
| --- | --- | --- |
| `063c` | BIOS ROM `372c..3743` | Slot 0 returns token `20180100`; other slots report `63c1`. |
| `0644` | BIOS ROM `30812..30877`, resident `06001412..06001477` | Mode 0/1 reads big-endian 16/32 bits; mode 2/3 writes 16/32 bits through the odd-byte bus layout. |
| `0674` | BIOS ROM `3a9c..3afd`, helper `4908` | Reset selected 32-byte statistics record from profile ID plus the verified zero template. |
| `0640` | BIOS ROM `3744..3757` | Return the canonical `TwcStvFrameState.clock_counter`; no second clock is allocated. |
| `0688` | BIOS ROM `3842..39d3` | Implement only the six observed game commands: `00,01,10,11,20,21`. |

The raw BIOS ID and game profile are provenance, not code copied into this
component. The implementation is ordinary freestanding C.

### Why the initial block remains invalid

Original game routine `06004a20` starts its checksum at `1234`, then adds 106
32-bit values read using `0644` mode 1 at offsets `0,8,...,348`. Routine `06004a8a`
compares that result with the stored 32-bit value at offset `350`. An empty block
therefore gives computed `1234` and stored `0`, causing the actual default path.

That original path clears 128 32-bit values, at sparse offsets `0..3f8`; calls
`0674`; calls its own default-score initializer `06040a88`; and writes its own
score records and checksum. The adapter does not synthesize a valid checksum,
default scores or successful validation.

Routine `06004b38` stores 21 seven-byte score records as two 32-bit values each,
starting at logical word index `40` (sparse offset `200`) and ending at index `69`
(offset `348`). This is inside the same bounded 512-byte dense block. Host tests
exercise that access shape with explicitly synthetic fixture data.

## Layout and bounds

`TwcNativeBackup` is 552 bytes on both the host check and the 32-bit SH2 target:

| Field | Bytes | Meaning |
| --- | ---: | --- |
| `game` | 512 | Dense odd-byte data for sparse token interval `[20180100,20180500)` |
| `stats` | 32 | Dense selected statistics for sparse token interval `[20183d80,20183dc0)` |
| `elapsed_total` | 4 | Private counterpart of the global elapsed-time statistic at sparse `20183d54` |
| `last_error` | 4 | Result of the current call; cleared at every base/access/timing operation |

For an even sparse address `base+offset`, the first logical data byte is dense
index `offset/2`. The original hardware accesses that byte at `address+1`, then
successive bytes at `address+3,+5,+7`. The native representation stores them
contiguously. A 16-bit access requires four sparse bytes; a 32-bit access requires
eight. The last valid game starts are `base+3fc` and `base+3f8`, respectively.

Unknown modes, odd addresses, underflow, overflow, a wider game span, and any
unmapped token report errors before modifying score/statistics data. The full
arcade per-game slot could require 1,920 dense bytes; this stage implements only
the 512 bytes actually required by the audited startup and score paths.

The counter token `20180000` and global statistic token `20183d54` are not general
`0644` mappings in this bounded implementation. `0640` reads the canonical
frame counter directly; `0688` updates its private statistic directly. A future
unadapted caller attempting either token through `0644` must be reported, not
silently answered with zero.

## Integration

Use `twc_native_backup.h` and link `twc_native_backup.c` with function sections
and linker garbage collection. Allocate one caller-owned `TwcNativeBackup` in
the kernel's reserved memory. Before original entry, after the input bridge has
installed profile slot 0 and ID `1a01`, call:

```c
int status = twc_backup_init(&backup, private_window);
if (status < 0) terminal_report(0x674, status);
```

`private_window` must be the same cached alias used by the relocated game and
the source-derived input services. Its original `06000600..060008ff` layout is
preserved in the private `06003d00..06003fff` window. The component accesses no
physical address itself. Valid non-overlapping caller pointers are required.

Install ordinary SH2 C ABI wrappers:

```c
/* 063c, no original arguments */
unsigned value = twc_backup_base(&backup, private_window[0x50]);
if (backup.last_error) terminal_report(0x63c, backup.last_error);
return value;

/* 0644: original R4=mode, R5=token, R6=value */
unsigned value = twc_backup_access(&backup, mode, token, data);
if (backup.last_error) terminal_report_arguments(0x644, mode, token, data);
return value;

/* 0674, no original arguments */
int status = twc_backup_reset_stats(&backup, private_window);
if (status < 0) terminal_report(0x674, status);

/* 0640, no original arguments */
return frame.clock_counter;

/* 0688: original R4=command; optional at this stage */
int status = twc_backup_timing(&backup, private_window,
                             command, frame.clock_counter);
if (status < 0) terminal_report_arguments(0x688, command, status, 0);
```

The example reporting function names are placeholders for the existing kernel
trap/report mechanism. Logging must retain the original mode, token, arguments
and PR; a value 0 is not sufficient to distinguish a valid read from a failure.
`last_error` here is a current-operation result, unlike the input component's
historical diagnostic field.

Successful write 16 returns the original dispatcher token `0600141c`; write 32
returns 0, matching the audited R0 behavior. R8–R14, PR and stack follow the
normal compiler ABI. Original caller-clobbered register values and the T bit
are not promised beyond the observed return contract. The audited game callers
do not use a write return value. `0674`/`0688` success is status 0 for the adapter;
their observed original callers do not inspect that return value.

Serialize storage and timing operations against input/credit updates. For a
`0664` wrapper that records a successful start, capture the player's session
byte `window[0x228 + player]` and, only after return 1, call
`twc_backup_record_start(&backup, continued)`. This maintains the selected
statistics record independently of the native input component's per-player
diagnostic counters. An unsuccessful start must not increment statistics.

### Statistics and time

Reset `0674` changes only the selected 32-byte record. Its first two bytes come
from `window[0xb8..0xb9]`, corresponding to original profile ID W `060006b8`;
the other 30 bytes are zero. BIOS template ROM `67b8..67f3` contains 30 verified
zero words on the sparse bus. Scores and global elapsed time remain intact.
The arcade checksum and mirror are replaced by private volatile bookkeeping;
no persistence across resets or physical coin-meter output is claimed.

| Command | Original effect implemented |
| --- | --- |
| `00` | Store current canonical clock at original L `840` → private offset `240` |
| `01` | Add elapsed clock since L `840` to global and selected game duration |
| `10`,`11` | Store player 0/1 start time at original L `830`,`834` → offsets `230`,`234` |
| `20`,`21` | Accumulate player duration; update unsigned maximum and minimum |

Elapsed subtraction wraps at 32 bits. Accumulation uses the exact signed-boundary
predicate of BIOS helper ROM `0ecc..0efa`, including its behavior for unusually
large input deltas; it is not substituted by a general saturation library.
Each successful timing command sets original dirty byte B `653` → offset `53`.
Clock values remain in the BIOS helper's units; no assumed conversion to seconds
is applied. Unsupported commands fail with `6881` without changing timestamps.

### Region parameter for the neighboring input bridge

The original BIOS sets L `06000248` at CPU ROM `3018..301e` from W `3068`.
That source literal is `1000` in supplied Japan `epr-20091.ic8`, and `4000` in
supplied USA `epr-17952a.ic8`. The credit-cap table uses bits 12..15; entry 4 is 24,
the remaining entries are 9. These are explicit ST-V profile choices for the
home-console adapter. Do not infer the value from a retail BIOS field at the
same address or treat the Saturn BIOS's USA/EU compatibility as this ST-V value.

## Build and verification

From the project root:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 native_cd_r03/boot_analysis/native_backup/build_verify.py
```

The helper builds and executes host tests, compiles a freestanding big-endian
SH2 object with the supplied Jo Engine compiler, verifies its machine type and
undefined-symbol list, and checks source input hashes and the specific BIOS
signatures/templates. It requires the user's supplied source inputs already in
their established project locations; no ROM binary is embedded here.

Observed results at this component checkpoint:

- 991 host assertions in three scenario groups passed. Repeated assertions
  inside access/checksum loops are included in that count.
- SH2 compilation succeeded with zero undefined external symbols.
- Full object functions and literal pools total 756 bytes; caller-owned state 552.
- The `063c/0644/0674` subset retains 348 code/literal bytes with garbage
  collection, so it needs 900 bytes including state before wrapper/alignment
  overhead. Linking optional `0688` and start statistics adds 408 code bytes.
- Host checks cover fresh checksum rejection, exact original clear/checksum
  spans, synthetic score round-trip, big-endian mixed 16/32 access, rejection
  without mutation, selected reset isolation, canonical-clock timestamps,
  wrapping elapsed subtraction, max/min, and the BIOS accumulation predicate.
- Those host/build checks did not establish SH2 execution. The subsequent
  captured emulator verification below supplies that separate evidence.

`verification.json` records exact source/header/object hashes and compile
arguments. The source/header were frozen before integration handoff. The
parent's existing original_boot and earlier original-entry probe are unchanged
by this directory.

## Subsequent captured execution: run05

`runtime_run05_verification.json` independently checks the actual 50-second
original_boot capture. Its 15 checks pass. The 512-byte private score block is
no longer empty: all 512 bytes match the original game's packing of 21 captured
seven-byte records from `0609914a`, followed by the original checksum. Both
computed and stored checksums are `832a3d1e`. The statistics record contains
ID `1a01` followed by 30 zero bytes, and the backup error field is zero.

The captured resident code hash also matches the frozen payload manifest.
The report records the state hash, code and score hashes, memory addresses,
checksum algorithm, native table-read verification, and SMPC command results.
It does not include ROM data or score-table bytes.

This establishes that the original startup score validation/default path ran
through the native adapter in the emulator. It does not establish gameplay,
physical-console compatibility, persistent saves, or audible sound. Sound was
disabled in that run; sound observations concern only control acknowledgements.
The later run06 failed after this checkpoint and requires separate diagnosis.

## Authorship and redistribution

The C adapter and test harness are authored for this project. No third-party
implementation source was incorporated. Their distribution follows the parent
project's chosen license. The proprietary BIOS and game program are inputs to
behavioral analysis and verification only; those binaries are not included in
this component. Rebuilding the C adapter itself requires no BIOS or game ROM;
the separate source-provenance check does require the user-supplied originals.
