# Isolated measurement: temporary boot body and complete timing service

This directory measures a possible extension of the frozen `145c51c5…07d49`
disc. It does not produce a disc, update the production payload manifest, or run
an emulator. The reviewed production image still uses a resident boot body and
the bounded `688/00,10,11` implementation.

The immediate reason for the measurement is the observed `688/20` stop in
`run25`: original call `0x06005d64`, return address `0x06005d68`, after 103
resource loads. The complete timing implementation already exists in the native
backup component, but adding it to the old resident layout exceeds its fixed
`0x06003d00` boundary. Moving the one-shot initialization body out of resident
memory provides sufficient space without moving that boundary.

## Measured sizes

| Isolated layout | Resident initialized bytes | Resident end | Bytes below `0x06003d00` | TRANSFER bytes |
| --- | ---: | --- | ---: | ---: |
| Frozen production layout | 9,180 | `0x06003cd8` | 40 | 84 |
| Temporary boot body, existing timing-begin service | 8,740 | `0x06003b20` | 480 | 536 |
| Temporary boot body, complete timing service | 9,060 | `0x06003c60` | 160 | 536 |

The boot body occupies 452 bytes, including its literal pools. Its replacement
resident entry stub occupies 12 bytes, recovering **440 resident bytes**. The
complete timing service adds 320 bytes relative to the split layout: its
60-byte wrapper, 288-byte `twc_backup_timing` and 64-byte `add_stat` replace the
92-byte begin-only implementation. The 552-byte backup state is already present;
this proposal adds no persistent state.

The combined measurement includes selectors `00`, `01`, `10`, `11`, `20` and
`21`. It does not add `twc_backup_record_start`, change input retention, or remove
diagnostic fields. Unknown commands and invalid backup slots still reach the
named `688` trap through the wrapper.

## Address layout and lifetime

`split_kernel.ld` links one ELF containing two explicitly exported ranges:

| Region | Range or entry | Use |
| --- | --- | --- |
| Retained retail BIOS | below `0x06000b00` | Unchanged |
| Resident entry | `0x06000d00` | 12-byte absolute jump stub |
| Resident kernel | `0x06000d00` to the linked end | Runtime services, report and state |
| Private arcade window | `0x06003d00..0x06004000` | Unchanged reservation |
| Original initialized program | `0x06004000..0x060fc000` | Unchanged destination |
| Program staging | `0x00200000..0x002f8000` | Loaded before takeover |
| Loader report | `0x002fe000..0x002fe100` | Excluded from the boot stack |
| Temporary stack top | `0x002fef00` | Existing transition value |
| Existing transition | `0x002ff000..0x002ff054` | Exact original 84 bytes |
| Moved initialization body | `0x002ff054..0x002ff218` | Used once before original entry |

The existing loader first reads `KERNEL.BIN` at `0x00280000`, checks its size and
FNV, and installs it at `0x06000d00`. It then loads the complete program stage;
that later load may overwrite the transient kernel staging buffer. Finally it
loads and checks the whole `TRANSFER.BIN` at `0x002ff000`. Thus both executable
ranges exist before takeover and neither relies on a staging buffer that will
be overwritten while it is executing.

The unchanged quiesce/transition path masks interrupts, stops the slave and
DMA, selects its private stack, disables and purges the cache, copies the full
program stage to high RAM, and jumps to `0x06000d00`. The new resident stub
changes only R0 and jumps to `0x002ff054`; it does not create a return frame.
The moved body performs the existing high-RAM state initialization and service
bindings, then makes the same nonreturning jump to `0x06004000`.

The original startup clears high-RAM BSS and VDP1 memory. Later its
`0x060540a4` path installs the original game stack from `0x06064e7c` before
entering `0x06004108`. This review does **not** claim that the original entry
immediately clears low RAM. The temporary code can be reclaimed after handoff
because no continuing service or callback targets it. The sole resident
reference into the temporary code page is the entry-stub literal at
`0x06000d08`.

## Relocation and stack evidence

`measurement.json` records 12 passing construction checks. Before linking, the
452-byte body and literal pools are byte-identical to the original object; the
only C-source change is its section attribute. The existing transition is also
byte-identical. The linked private window and all resident limits retain their
original values.

The independent review in
`../../../boot_analysis/rtc_guard/boot_transfer_independent_review.json` passes
26 checks. It validates all 24 absolute relocation targets and their in-place
addends, internal PC-relative branches and literal loads, indirect resident
calls, the final original-entry jump, section exports and the absence of
resident callback references into the transient body. SH `R_SH_DIR32` uses
partial in-place addends here; the backup-state-plus-508 literal is checked as
such rather than treating its zero explicit RELA addend as the entire value.

`audit_stack.py` recompiles the existing initialization callees with compiler
stack-usage metadata and verifies their allocated code/data sections against
the production objects. Its conservative acyclic call-chain bound is 60 bytes,
counting tail calls as nested. The lowest possible address under that bound is
`0x002feec4`, 3,524 bytes above the loader report and below the transfer page.
The initialization helpers do not enable interrupts; the existing masked
takeover contract excludes interrupt stack growth until original entry. This
is an initialization bound, not a bound on later original-game stacks.

## Complete timing semantics retained by the measurement

The full service uses the canonical `TwcStvFrameState.clock_counter` and the
existing byte-wise big-endian backup accessors. Selected-statistic fields at
dense offsets 10, 14, 18 and 22 are not longword aligned, so they must not be
replaced by SH-2 aligned longword accesses.

Selectors `20/21` compute the unsigned 32-bit difference from the respective
player timestamp, update total, unsigned maximum, and minimum (zero means
unset), then publish the existing dirty flag. Selector `01` accounts for the
global session interval. The BIOS accumulation rule is preserved exactly:
addition wraps modulo 32 bits, and saturation to `0xffffffff` occurs only when
the old value has bit31 set and the wrapped result does not. This is not a
general unsigned saturation helper. Successful slot-zero validation clears
`last_error`; invalid slots and unsupported selectors remain controlled stops.

For the captured `run25` witness, the canonical clock is 24,615 and the P1
timestamp is 7,710. The pending `20` operation therefore has a delta of 16,905
(`0x4209`). This is an expected result derived from the stopped old image, not
an observed result of executing this isolated prototype.

## Reproducing the measurements

These scripts intentionally use the frozen production build objects and its
recorded compiler commands. Run them while that baseline is present, or first
restore its matching source/build snapshot. They are not generic production
build entry points.

```sh
python3 native_cd_r03/original_boot/prototypes/boot_transfer/measure_boot_transfer.py
python3 native_cd_r03/original_boot/prototypes/boot_transfer/audit_stack.py
python3 native_cd_r03/original_boot/prototypes/boot_transfer/measure_with_full_timing.py
python3 native_cd_r03/boot_analysis/rtc_guard/review_boot_transfer.py
```

The full timing measurement uses the separate footprint wrapper in
`../full_timing_build/kernel.c`; it reuses the old compile selection only for
measurement. A production integration still requires explicit flags, profile
validation and matching payload metadata.

## Requirements before a native test

1. Keep the combined ELF link and explicitly export `.text`/`.data` to
   `KERNEL.BIN` and `.transfer` to `TRANSFER.BIN`. Exporting the whole sparse ELF
   to a single flat binary would include the large address gap and is invalid.
2. Regenerate every resident address, original-program patch, payload checksum
   and disc from the same link. Loading only the old 84-byte transfer file would
   leave the moved body absent.
3. Preserve the linker assertions for the resident entry, `0x06003d00` limit,
   private window and `0x00300000` transfer-page end.
4. Check the complete-service wrapper and retained trap in the final linked
   image; keep invalid-command and invalid-slot failures explicit.
5. Use a fresh native boot. A saved state from the old resident layout cannot
   validate this new layout.

No emulator execution, gameplay result, or physical Saturn result is claimed
for this proposal. The full measurement records unchanged SHA256 values for
the live disc, live kernel and live payload manifest.
