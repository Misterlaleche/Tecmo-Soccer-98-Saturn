# Tecmo ST-V service boundary for a native Saturn CD kernel

This component implements **three proven leaf services**, an optional fourth,
and a source-derived home-console adapter for input/credit services610/664.
The leaf routines retain the original SH2
calling convention, against a private state window. It does not provide a full
ST-V BIOS replacement or claim that the original game can yet start through all
BIOS calls. In particular, the first service called by the game, slot `0x628`,
performs substantial platform reset work and must remain an observable trap
until an appropriate Saturn implementation is verified.

## Integration

Compile `twc_stv_leaves.s` using the project's big-endian SH2 toolchain. Include
`twc_stv_leaves.h` from C. The linker must supply the symbol
`_twc_stv_window`; the current kernel design assigns it `0x06003d00` and reserves
the entire interval `[0x06003d00,0x06004000)`.

The window mirrors the address layout of original ST-V RAM
`[0x06000600,0x06000900)`. It is storage owned by the new kernel, not a snapshot
of initialized firmware. Binding a function pointer does not initialize any
credit, input, configuration, event or backup state.

| Original slot | Private slot offset | Native symbol | Exact contract |
|---|---:|---|---|
| `0x06000660` | `0x60` | `twc_stv_copy20` | R4 is destination; copy **20 decimal bytes** from private `+0x140`; preserve original R0. |
| `0x06000668` | `0x68` | `twc_stv_queue_pop` | Pop notification byte using read/write indices at private `+0x15e/+0x15f`, data at `+0x170`; empty returns 0, nonempty returns sign-extended byte. |
| `0x0600066c` | `0x6c` | `twc_stv_copy4` | R4 is source; copy four bytes to private `+0x228`; preserve original R0. This is not another queue pop. |

The native entry points have no allocator, standard library, Jo, CD, ROM,
hardware-register or other service dependency. They do not change PR, GBR,
the stack pointer or callee-saved registers. Their exact caller-clobbered
registers and SR.T behavior are retained, rather than relying on a guessed C
prototype. For both copy functions SR.T ends set; the queue comparison leaves
SR.T set for empty and clear for nonempty.

The caller must provide readable/writable buffers and properly initialized
state. These are faithful leaf implementations, not checked host APIs. Queue
indices must satisfy the original valid-state invariant `0..15`; no extra
malformed-state branch has been inserted into the assembly. No event producer,
credit award, start acceptance, free play or fake successful return is supplied.

Bind only the three implemented slots. Unknown slots should retain the kernel's
per-slot trap, recording the slot and caller PC. In the verified game, R10 is
computed as `(pointer to slot668)-8` at `0x0600415e..0x06004162`, then dereferenced
and called at `0x06004184`. The private table must therefore preserve the original
eight-byte separation between slots `660` and `668`.

## Verified original source and scope

The source of the three exact contracts is the user's supplied JP ST-V BIOS
`epr-20091.ic8`, raw SHA-1
`eff0f54c70bce05ff3a289bf30b1027e1c8cd117`. Adjacent-byte swapping produces CPU
order with SHA-256
`9163bd0f1727b390c9859dc033454f1ffd56528578d89f27381a3b9421bd8fd1`.

The firmware copy descriptors map CPU ROM `0x30000..0x323ff` to runtime
`0x06000c00..0x06002fff`. The services audited here are:

| Slot | CPU ROM entry | Original runtime entry | Executable bytes |
|---|---:|---:|---:|
| `660` | `0x308e0` | `0x060014e0` | 30 |
| `668` | `0x30598` | `0x06001198` | 40 |
| `66c` | `0x305c8` | `0x060011c8` | 30 |

The new source expresses those bounded routines directly. The only executable
changes are the displacements of their PC-relative `MOV.L` state-address loads;
the corresponding literal values resolve to private storage. All branch
displacements and delay slots remain identical. No full firmware, game payload,
BIOS snapshot or captured resident image is stored in this component.

## Reproducible checks

From the project workspace:

```sh
python native_cd_r03/asset_tools/stv_services/build_contract.py
python native_cd_r03/asset_tools/stv_services/audit_patch_sites.py
```

The first command builds a freestanding link-only ELF and runs
`test_contract.py` against the supplied BIOS. The current result is 11 passing
checks, including all 100 executable instruction bytes, the three relocated
state literals, rejection of a changed instruction in each function, and absence
of unresolved symbols or relocations in the final ELF. See `verification.json`.
This is structural equivalence evidence; it is not an executed console test.

The leaves occupy **116 bytes**, including alignment and three address literals.
They allocate no data. The kernel separately reserves the 768-byte private
window. Adding these leaves to the independently measured 4,472-byte direct-CD
component and the private window gives an arithmetic subtotal of 5,356 bytes;
7,700 bytes remain within the proposed 13,056-byte resident interval before
other kernel code/data. That arithmetic is not a substitute for the integrated
link map.

`leaf_contract.ld` is only a footprint/equivalence linker script. Its code entry
at `0x06002000` is not an instruction to install there alongside another image.
The actual kernel linker owns final placement.

### Optional slot634 configuration copy

`twc_stv_config.s` and `twc_stv_config.h` provide a separate optional leaf,
`twc_stv_copy8`, for original slot `0x06000634` (private slot offset `0x34`).
It preserves R0 and copies eight bytes from
`private+0x19e+sign_extend8(10*B(private+0x50))` to the destination in R4. No
initial configuration values are supplied. The sign extension and ascending
copy order match the original ROM `0x4dc0` routine exactly.

Build and verify this optional component with:

```sh
python native_cd_r03/asset_tools/stv_services/build_contract.py --config
```

`config_verification.json` records nine passing checks, including all 24
instructions, both private address literals, mutation rejection, and source
bounds for all 256 byte-valued indices. It occupies 56 bytes including literals,
with no data allocation. Structural equivalence does not establish a valid
initial game profile or count as a hardware execution test. Binding this optional
slot is a separate integration step driven by the observed original boot path.

## Data-only patch inventory

`audit_patch_sites.py` verifies the known call-site inventory against the user's
EPR SHA-1 `f66cc955181720661a0334fe67fa5750ddf9758b` and writes
`patch_manifest.json`. It verifies **47 instruction references to 34 distinct
literal-pool words**. It does not modify the original EPR or any loaded image.

Each manifest entry records the instruction site, the exact literal address,
expected old BE32 value, and replacement value for the private window. The
patcher should verify the original value before replacing only that four-byte
data word. This inventory is a set of audited references, not a proof that every
indirect BIOS reference in all game paths has been recovered.

Two direct state references must move with the slots:

| Original data | Verified game use | Private offset |
|---|---|---:|
| `0x06000728` | Signed word read at `0x0605dc12`, complemented and passed to `0x060624a6`. | `0x128` |
| `0x06000798` | Long read at `0x060050dc`, then masked with `0x40`; preserve all four bytes through `0x79b`. | `0x198` |

## Native home-console input adapter

`twc_stv_bridge.h/.c` combines the pad layer, clock arithmetic and the separately
audited state core in `boot_analysis/native_input/twc_native_input.h/.c`.
The caller supplies an 88-byte `TwcNativeInputState` and a 48-byte
`TwcStvFrameState`. Call `twc_bridge_init` before original entry, then use
`twc_bridge_tick` as the body of the native 610 wrapper and `twc_bridge_start`
as the body of 664. Negative returns must reach the kernel's visible failure
report. Start returns 0 or 1 for the actual game's request; polling never starts
a game or consumes a credit by itself.

The adapter uses the source-derived fresh two-player/shared-credit profile.
L on each standard pad is an explicit conversion choice for that player's coin
switch. Credits are awarded on the source-defined release edge, and a held
button does not repeat. Dpad/A/B/C/Start map to the corresponding logical arcade
signals. X/Y/Z/R are currently unmapped. No physical Saturn backup memory is
used. Private accounting replaces arcade EEPROM persistence and cabinet output
pulses; this is a documented home-console adaptation, not a claim that every
firmware instruction executes unchanged.

### Physical pad sample and original game controls

`twc_pad_hw.c` uses the standard-pad direct protocol in Sega's SMPC manual
page 97/Table 3.36. It temporarily selects both controller ports, samples the
four TH/TR phases with at least 2 microseconds settling, and returns to SMPC
control mode. It masks interrupts around that transaction and retains the last
sample while SMPC is busy. It does not issue INTBACK or modify the SMPC command
queue. Connected/unsupported masks and busy/sample counts remain observable.
This direct-port coexistence still requires native runtime verification.

The original game's INTBACK packer does not use incoming Saturn pad data directly:
it reads arcade bytes through the literal at `0x060629ac`. The kernel must verify
that literal is `0x20400001`, then redirect it to the exported 12-byte
`twc_jamma_mmio_shadow`. This array begins entirely `0xff` and is updated at
offsets 0/2/4/8/10 with active-low A/B/C/E/F. The original packer instructions stay
unchanged. Updating only the credit state would not provide game controls.

### Clock and ABI

`TwcStvFrameState.clock_counter` is the canonical private mirror of the original
counter at `0x20180000`; 640/644/688 adapters must share it. The fraction stays at
private offset `0x158`. The pure clock helper implements the verified
`0x55929fad` ADDV behavior and saturating counter increment, and is not itself
a replacement for 610.

The original caller at `0x0605e780` preserves R0–R7, PR, GBR, SR, MACH and MACL;
ordinary SH2 C preserves R8–R14. These modules use no GBR/VBR context. The 664
transaction saves/masks/restores SR to serialize credit consumption with IRQ
updates. Slot 618 is the default ST-V VBlank handler installed by the reset path;
there is no additional 618 call inside the decoded 610 routine.

### Verification and footprint

```sh
python native_cd_r03/asset_tools/stv_services/build_bridge.py
```

`bridge_verification.json` records 12 passing pad protocol scenarios and 128
bridge assertions. These cover logical inputs, original-packer shadow bytes,
coin press/hold/release, SMPC busy retention, actual start/continue consumption,
clock gating, preserved state boundaries and explicit unsupported/error paths.
The combined SH2 link has no undefined symbols or relocations: 2,884 bytes of
text/constants including the state core, 12 bytes of owned shadow storage, and
136 bytes of caller state. The 3,032-byte subtotal excludes native wrapper/link
alignment, the optional 634 leaf, and later backup/statistics support.

These are host behavior and native compilation checks. They do not constitute
an executed Saturn/emulator test. Sources and the explicit mapping decisions are
recorded in `input_provenance.json`.

## What remains unresolved

### First call: slot628

The initial copied pointer at BIOS CPU ROM `0xc28` contains the text `SEGA`, not
a callable resident address. The BIOS installation loop at CPU ROM
`0x29a..0x2b0` later writes slot `0x06000628` using the offset at `0x550` and value
at `0x5a4`, binding it to BIOS ROM `0x000034c4`.

Independent firmware decoding found that this routine calls `0x34e6`, handles
display state, changes interrupt masks, invokes multiple BIOS routines, resets
interrupt/vector state, and copies two groups of 128 longwords into low RAM.
It cannot be justified as an empty function. Nor can it simply run from the
Saturn BIOS at the same ROM address: that ROM contains different code. The
retail kernel below the new resident interval must remain intact while the
required reset effects are mapped deliberately.

### Initial state and service dependencies

The 16 bytes at BIOS CPU ROM `0x672c` are a factory-configuration block:
`000000000100010100000000000808fd`. They are **not** the 20-byte published state
at RAM `0x06000740`. The latter is derived from configuration, credit/remainder
storage and session flags. This component does not substitute that factory block
for a snapshot or silently manufacture zero-credit/free-play state.

Further decoded service contracts, useful for the next implementation step:

| Slot | Installed entry | Finding and remaining dependency |
|---|---:|---|
| `610` | `0x06000d14` | Calls input/state routines and a substantial resident processing path. Home-console adapter described above; not a leaf/no-op. |
| `634` | BIOS ROM `0x4dc0` | Optional leaf implemented above. Copies eight bytes to R4 from `0x0600079e + sign_extend8(10*B(0x06000650))`. Needs valid game/config state. |
| `63c` | BIOS ROM `0x372c` | Returns `0x20180100 + sign_extend16(0x0f00*B(0x06000650))`; points into arcade backup storage. |
| `640` | BIOS ROM `0x3744` | Calls slot644 with R4=1, R5=`0x20180000`, R6=0. Requires backup-memory mapping. |
| `644` | `0x06001412` | Dispatches odd-byte-strided BE16/BE32 reads and writes for mode0/1/2/3. Its caller-provided memory address must be valid on the target. |
| `664` | `0x060016b0` | Source-derived fresh-profile start/credit transaction included in the native state/bridge component above. |
| `674` | BIOS ROM `0x3a9c` | Backup/statistics operations and further service calls. |
| `688` | BIOS ROM `0x3842` | Substantial statistics/time bookkeeping with mode dispatch and backup accesses. |

The optional634 leaf and home-console610/664 adapters are implemented here.
Other services in this table require their separate modules. No unknown service
has been replaced with a successful stub; native runtime verification of the
new input adapter and remaining backup/statistics integration are still required.

## Primary reference source and license scope

Read-only upstream sources are in `upstream/`, fetched from
[romjapan/saroo-stv at commit511b601](https://github.com/romjapan/saroo-stv/tree/511b601aa40937c49671a27eb7eef3ab28e96ab7).
`upstream/sources.json` records each exact Git blob identity, and
`upstream/LICENSE` preserves that repository's MIT license.

Those files supplied useful hypotheses, but several routines/profile guards
are specific to the upstream supported games. The generic alternate queue
implementation also returns zero on empty where this JP BIOS's adjacent
slot670 routine returns minus one. Some upstream player-input ROM comments do
not match the supplied JP BIOS. The native leaves above were therefore checked
against the supplied BIOS rather than transplanted wholesale.

The upstream MIT license applies to the upstream files. It is not a license
grant for Sega firmware, Tecmo game data, or a captured BIOS state. No claim of
independent clean-room provenance is made for the direct instruction-equivalence
analysis of the user-provided firmware.
