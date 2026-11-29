# Retain genuine START presses until the original game reads them

This component adapts the original game's input timing to synchronous CD loads.
It retains genuine native pad press transitions, delivers each pending START
once at the original game input-snapshot boundary, and lets the unmodified
game decide whether to call its credit/start service. It does not set credits,
select a player, call service 664, or turn a held button into repeated presses.

The bounded policy covers START for both players. D-pad/A/B/C input, the
original repeat/history tables, and coin processing keep their existing paths.
Multiple presses by one player before the next snapshot coalesce into one bit.

## Measured component and status

`python3 build_verify.py` passes **310 assertions in 15 host cases**, using the
real `native_input/twc_native_input.c` recorder. GCC 8.2.0, `-m2 -mb -Os`, emits:

| Part | Code and literals |
| --- | ---: |
| `twc_start_edges_latch` | 28 bytes |
| `twc_start_edges_consume` | 68 bytes |
| `twc_start_edges_tail` | 12 bytes |
| Total | **108 bytes** |
| Additional BSS | **0 bytes** |

Caller growth is measured by the integration owner. The standalone authored
test link has no undefined symbols. These checks do not execute the game or
modify a disc. No accepted START transaction is claimed from host tests.

An independent reviewer repeated the host suite and native compile/link and
checked the emitted SR critical section, callee-save/PR behavior, both original
callers and P1/P2 ordering. No ABI or bounds blocker was found for this profile.
The review is saved at `../../rtc_guard/edge_retention_review.json` and explicitly
limits this conclusion to static/host verification before a new native run.

## Producer contract

Call `twc_start_edges_latch()` **once after a successful native bridge tick**.
Do not call it after a failed tick or repeatedly without refreshing the native
input record. Its source is byte `0x06003e2d`, the low byte of the private
system press word at window `0x06003d00 + 0x12c`.

`twc_bridge_tick` calls the pad poller and then `twc_input_poll` on every tick.
The latter computes `record(window, 0x128, current)`: its pressed word is
`~old & current`. A busy hardware poll keeps the previous raw pad values but
still refreshes this record, producing zero new presses for a held input.
Disconnection gives a release. Initialization sets the raw pads to `0xffff`
and clears this native input-record range.

| Native system press bit | Meaning | Original game output bit |
| --- | --- | --- |
| `0x10` | Player 1 START | `0x0800` at `0x06077f6c` |
| `0x20` | Player 2 START | `0x0800` at `0x06077f6e` |

The producer ORs only `0x30` into a private pending word. Integration defines:

```text
_twc_pending_start_edges = _twc_kernel_report + 68
```

This report field must start at zero and be described as pending START bits
in the enabled report/profile. A terminal trap may overwrite it because no
normal producer or consumer executes afterward. No additional BSS is needed.

## Consumer and original-function patch

The original snapshot leaf at `0x060043e4` is called at `0x0600418e` and
`0x060041c8`. It has no arguments, preserves R8–R14, and uses no subroutine
calls. Neither caller relies on a return value in R0 or an output T flag.

Hash-gate the supplied EPR and the **10-byte epilogue at raw `0x44e6`**:

```text
original:    6bf6 6cf6 6df6 000b 6ef6
replacement: d001 402b 0009 [BE32 address of _twc_start_edges_tail]
```

The literal is aligned at runtime `0x060044ec`. R8–R10 have already been
restored. The authored 12-byte tail restores R11–R14, then branches to the
consumer. PR still contains the original caller's return address. This hooks
both callers without relocating the body or changing a stack boundary.

The consumer raises SR.I to 15, reads the pending word, replaces **only**
`0x08000800` in the 32-bit game press packet at `0x06077f6c`, clears pending,
and restores the complete entry SR. The retained native transitions become
the canonical START edges. Every non-START output bit remains unchanged.

Replacement of these two bits is deliberate. The original SGL decoder runs
before the new native pad poll in VBlank, so the same physical press can reach
its legacy shadow path later. Merely ORing pending bits into the game packet
could deliver a press now and again through SGL next frame. The regression
for this delayed copy failed with the OR-only consumer and passes after the
START-mask replacement.

The consumer is a leaf and preserves R8–R14, PR and GBR. Its brief interrupt
mask prevents the VBlank producer from racing the acknowledge. An interrupt
before the mask contributes to this snapshot; one after restoration retains
its new transition for the next snapshot. This is a single-master producer /
consumer contract; no slave or NMI producer is installed.

The emitted consumer uses R0/R1/R2/R3/R5/R6/R7 as scratch; R4 is incidentally
unchanged. At the first original return site, subsequent code reloads R2/R3,
gets R0 from service 668, and reloads R4–R7 before their next use. The second
caller reloads R4/R2/R3 and, when needed, R1. Neither relies on a value returned
from the original snapshot in those scratch registers.

## Reproducible build

From this directory, run:

```bash
python3 build_verify.py
```

`--build-dir /tmp/twc-start-edges` can move intermediates out of the workspace.
The verifier accepts `--cc`, `--sh-cc`, `--epr`, and `--output` overrides.
`verification.json` contains the exact native and host commands, symbols,
section sizes, patch contract and source hashes.

The native build first uses GCC `-S` on `twc_start_edges.c`, appends
`twc_start_edges_tail.s`, and assembles the combined file. The tail is in the
consumer's section so its short BRA resolves locally. Assembling the tail as
an independent file is unsupported by this SH assembler for an undefined
external branch target. Integrate the combined object once; do not also
compile the C file into a second object.

## Source and observed evidence

The program source is the user's hash-verified `epr20819.24`:

```text
SHA256 01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c
```

`source_provenance.json` hashes the specific original ranges and native
recorder/bridge sources. The component is authored adapter code, with no
game payload embedded. The epilogue signature above is a small verification
signature for a locally supplied program.

The independent state comparison is `../start_delivery_analysis.json`.
In run11_start, START reached the original held word (`0x0800`), but its
original press word remained zero, the credit stayed one, and accepted starts
stayed zero. Both states have process 1 waiting at `0x06006b1c`; its next
branch returns to the START polling call at `0x06006a9c`. Process 7 is blocked
in an ordinary CD read. The scene therefore has a START polling loop; it is
not evidence of an incorrect key mapping or a scene that never checks START.

That capture's video failed because storage filled. Its valid MCA and salvaged
partial video remain labeled incomplete. This analysis does not manufacture a
successful capture receipt. The actual acceptance of a START after integrating
this component requires a new, verified execution capture.
