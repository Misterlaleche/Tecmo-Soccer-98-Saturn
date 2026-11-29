# A/B/C/START retention — isolated measurement

Historical measurement checkpoint. The later production integration is in
`../../action_edges/`; the identities and measurements below describe this
archived experiment and are retained unchanged.

This directory measures a bounded extension of the existing START adapter. It
does not modify the live disc, kernel or payload manifest and has not been run
in Mednafen or on Saturn. The production image remains BIN SHA-256
`145c51c51db1e7d8bbafcd4c1343e3f9ae6b9c517192bf6efc08799abdc07d49`.

The motivating observation is an A press sampled successfully while the game
was synchronously loading a new team resource. The main loop did not copy that
one-frame SGL edge before it disappeared. Sampling recovery and retaining an
edge until the main snapshot are distinct requirements.

## Proposed contract

The producer still runs once after a successful native input tick. It reads
the two aligned private fresh-press words at `06003e0c` and `06003e14`. The
existing native recorder updates both words on every tick, including a busy
sample that retains the previous logical port values.

| Button | Private player press bit | Original game bit per player |
| --- | ---: | ---: |
| A | `0001` | `0400` |
| B | `0002` | `0100` |
| C | `0004` | `0200` |
| START | `0400` | `0800` |

The player's START bit is an exact duplicate of the system START edge for this
native profile. Every host poll compares both representations. The separate
source audit in `../../../boot_analysis/input_injection/button_retention_mapping.json`
derives A/B/C from the original formatter and checks the two-player mask.
The team's confirmation mask accepts A/C/START; retaining B preserves its
actual game bit and does not redefine B as confirmation.

P1 occupies the high half and P2 the low half of the pending word, in the
game's bit representation. Valid pending bits are `0x0f000f00`. The same
four-byte alias at report offset68 is reused. This is **incompatible with the
version4 pending representation**, which uses bits `10/20` for START only.
Any promoted implementation must select and document a distinct profile;
version5 is proposed. The measurement keeps the existing function/symbol
names only to replace one object and measure the actual linker effect.

The consumer masks master interrupts briefly, replaces only the four selected
action bits per player, acknowledges pending state, then restores the complete
entry SR. Its expression

```c
original ^ ((original ^ pending) & 0x0f000f00u)
```

is a bitwise selection: outside the mask it preserves `original`; inside it
selects `pending`. Replacement suppresses a delayed SGL copy of an already
delivered press. Direction bits remain from the original snapshot. The adapter
does not directly write other game input words, and the original input history
and direction-repeat code continue to execute.

## Measured result

Run from the supplied project workspace:

```sh
python3 native_cd_r03/original_boot/prototypes/input_buttons/measure_action_edges.py
```

`measurement.json` records the exact commands and hashes. The host suite uses
the actual native input recorder and passes **7,155 assertions in 268 cases**:
all 256 two-player button combinations; each button pressed and released while
120 ticks pass without a main snapshot; delayed SGL duplicate suppression;
held values; unrelated bits; coalescing; a new event after acknowledgement; and
full SR restoration. The unchanged START-only component fails the expanded
contract, recorded as the negative baseline.

The SH2 producer is 84 bytes. The consumer is 48 bytes plus the unchanged
12-byte original-epilogue tail: **144 bytes total**, replacing the previous
108-byte component. An isolated link with all the real current kernel objects
ends at `06003cfc`, **36 bytes larger and four bytes below the existing limit**.
It allocates zero new BSS and leaves the private window at `06003d00`. The
original linker assertion remains active.

The first equivalent implementation used separate AND masks and exceeded the
limit by four bytes. Its source and measurement are preserved in `variants`.
Using one-mask XOR selection recovered eight bytes without changing the
contract or removing validation.

The linked `build/kernel.elf` is **a footprint probe, not a bootable release**:
it deliberately retains the old report header from the unchanged production
objects. No disc is built and it must not be executed. A real integration must
set the new report version, update the pending-field schema and perform a
fresh boot with independently checked artifacts.

## Deliberate limits

Only fresh action edges are retained. Holding a button does not regenerate
presses. Multiple presses of the same button before a snapshot coalesce into
one bit; different buttons preserve their presence but not their order.
A press can survive a loading transition into the next game context. No
context-expiry policy or bounded event queue is implemented. Those semantics
need an explicit integration decision and actual game testing.

This directory does not establish gameplay, menu confirmation after a blocked
load, or physical Saturn timing. It supplies a measured candidate that fits
the existing resident reservation without changing the current experiment.
