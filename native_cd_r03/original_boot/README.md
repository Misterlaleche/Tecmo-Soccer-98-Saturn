# Original-program resident bridge

This is a separate development disc that loads the complete initialized World Cup ’98 program and enters its original SH-2 startup at `0x06004000`. The retail Saturn BIOS remains resident. A small native CD bridge and a private ST-V service/state window stay below the original program. It is an instrumented porting experiment, not a completed game.

The baseline `runtime/` and `direct_cd_probe/` projects are independent of this project. This loader uses JoEngine only before takeover. Once the original program starts, the resident bridge has no JoEngine, libc, or slave-CPU dependency.

## Build

From the workspace root:

```sh
python3 native_cd_r03/original_boot/build_original.py
```

The default build binds the original reset service `0x06000628` to a controlled trap. To exercise the separately derived Saturn-compatible reset:

```sh
python3 native_cd_r03/original_boot/build_original.py --retail-handoff
```

`--config634` additionally binds the exact profile-copy leaf. It does not initialize a profile or invent configuration data. Each build replaces this directory’s current image, so retain the previous image and its manifests before a later experiment. Do not rebuild an image while the emulator is reading it.

`--game-adapters` adds the two source-audited cartridge-table readers and the Saturn sound-port bridge. It can be combined with `--retail-handoff`. The table readers load the exact ACCT/CAPA ranges from `PROGRAM.BIN` through the native CD reader, verify their FNV values, and call the unchanged original table parsers. Two original sound-port stores become calls to a register-preserving Saturn SMPC adapter; their existing software-shadow stores remain as delay slots. This does not assert that audio output has been tested.

`--native-input` requires `--retail-handoff` and enables the exact `0x634` profile-copy leaf. It initializes the explicitly fresh slot-0 policy, binds native input/clock/credit publication at `0x610` and credit consumption at `0x664`, and redirects the original INTBACK packer’s one audited arcade-input literal to a twelve-byte native shadow. The packer’s original code remains unchanged. Standard Saturn D-pad/A/B/C/Start are mapped; L is the home-conversion coin switch, with credit awarded on release. X/Y/Z/R are currently unmapped. Physical arcade accounting persistence and cabinet outputs are private volatile bookkeeping in this conversion.

The default `--region-word 0x4000` is the derived USA ST-V policy word and selects a 24-credit cap. Japan’s source word `0x1000` selects a nine-credit cap. This is an explicit port policy argument, not a value read from the retained retail BIOS API at `0x06000248`, which remains untouched. Both exact values were traced to ST-V ROM `0x3068`; the hardware audit records their provenance.

`--native-backup` requires native input. It binds `0x63c`, `0x644` and `0x674` to a bounded volatile score/statistics store and `0x640` to the same native frame clock used by `0x610`. The store has512 score bytes,32 selected-game statistics bytes, elapsed time and an error word. Arcade backup addresses are opaque tokens translated by the accessor; they are never dereferenced as Saturn pointers. Fresh score bytes are zero and deliberately fail the original checksum, allowing the original game to clear the block and install its own defaults. Invalid modes, slots or bounds terminate with a recorded error. No physical save RAM is written, and this is not persistent saving. The additional `0x688` timing/statistics path remains a controlled trap until separately integrated.

The default SDK location is `cd_environment/sdk/joengine-2026.7`; `JO_SDK_DIR` can override it. The build uses the supplied SH GCC 8.2.0 toolchain, the shared SDK build lock, the native mastering tools prepared in `cd_environment`, and the independent disc verifier. No game or BIOS download is performed. `--epr` can select another local copy of the exact hash-gated World Cup program; the Soccer variant is rejected.

## Disc contents and source integrity

`prepare_payload.py` verifies the full program SHA-256 before producing `PROGRAM.BIN`. It preserves all `0xf8000` initialized bytes from raw EPR `[0x4000, 0xfc000)`. The only edits are recorded individually in `payload_manifest.json`:

- Fifty unique PC-relative literal cells have 67 recorded `MOV.L` references and move audited ST-V service/state addresses by `+0x3700`. This includes the upper initialized clone and the uncached port-shadow alias. The independent peer manifest is required to be a subset. An opcode scan does not prove the absence of addresses constructed another way.
- Three twelve-byte entry patches redirect filesystem initialization and the ordinary/protected file readers to the resident CD bridge. Every original entry byte is checked before replacement; every changed byte must belong to an explicit patch interval.
- Common retail BIOS service literals remain unchanged.

With `--game-adapters`, five further edits are recorded: two table-entry jumps, one sound-bridge pointer, and two two-byte sound-store instructions. The preparer verifies that both table spans in the patched program remain exactly equal to the original EPR. Each manifest patch has an explicit byte length.

The disc carries all 234 bounded resource records from the verified cartridge catalog. Exactly three files—`TECMO.DAT`, `TITLE_S.BIN`, and `TITLE_W.BIN`—use the separately verified native-format decoded outputs. The other 231 files preserve their catalog spans. Their presence does not assert that every resource has been decoded or that all later engine paths are supported. The initial image has 241 ISO root files, below the bootstrap’s 256-entry directory limit. The native reader supports the larger bounded ISO root directly.

No whole ROM image or BIOS payload is embedded as a kernel dependency. The program and game resources are local input-derived material and must be handled accordingly when packaging.

## Memory and takeover

| Region | Purpose |
| --- | --- |
| `0x06000000..0x06000b00` | Retained retail BIOS code, vectors, and API/state area |
| `0x06000d00..0x06003d00` | Linker-bounded resident code, report, CD scratch and BSS |
| `0x06003d00..0x06004000` | Private 768-byte ST-V window; original `0x600..0x900` plus `0x3700` |
| `0x06004000..0x060fc000` | Full initialized original program, before its genuine startup clear |
| `0x00200000..0x002f8000` | Full program staging buffer, reusable by the game after takeover |
| `0x00280000` | Transient kernel staging, used and copied before full program staging |
| `0x002fe000..0x002fe100` | Bootstrap report |
| `0x002fef00` | Transition stack top |
| `0x002ff000` | 84-byte one-way transition |

The loader hashes the retained BIOS region before and after installing the resident image, verifies every payload length and FNV checksum, stops slave work, ends SMPC continuation, waits for DMA, and synchronizes manual VDP1 framebuffer change. The transition masks interrupts, switches stack, purges/disables cache, copies the full program, and enters the resident kernel. The kernel initializes only its own BSS and private window before jumping to original startup. It does not reproduce the original RAM/framebuffer clears in host code.

The original program is allowed to perform its own clear and reset sequence. The upper initialized clone is therefore loaded faithfully even though startup later clears that RAM. There is no jump directly to a later callback to bypass an unresolved startup service.

## Service contracts

Only audited callable slots receive trap pointers. Known data at original `0x64c`, `0x650..0x65f`, and `0x6b8..0x6bf` is not overwritten with pointers. Unseeded state is explicitly zero; it is not represented as a complete arcade BIOS initialization.

The native `0x660`, `0x668`, and `0x66c` leaves retain their verified instruction behavior, including registers that the original caller expects to survive. Small wrappers increment separate counters without changing those leaf inputs or the original return address. The queue-pop service returns zero only for the proven empty-queue condition. Other unresolved services capture their original slot, return PC, inferred call PC, arguments, SR, SP, GBR and VBR, then stop with interrupts masked.

The optional reset shim uses the audited retail BIOS’s own vector tables and services to remove the bootstrap’s callbacks, resets the relevant SH-2/SCU state, and uses Saturn `SNDOFF` rather than arcade PDR2 wiring. It verifies required resident entry points. A nonzero result records the exact error and stops. It does not provide the arcade input, credit, event, or callback publisher.

The filesystem replacements retain the observed busy-byte write at `0x0607931c`. They accept the original name/destination arguments and ignore R6. Bounds come from the containing physical RAM/VRAM region. A missing file, invalid pointer, capacity violation, timeout or failed CD operation records an error and stops. Each successful file read records full-file FNV, size, destination, LBA, caller and backend counters. There is no GFS use after takeover.

## Evidence

`build_report.json` identifies the exact compiled and mastered images. `disc_verification.json` checks sector encoding and file contents independently. `payload_manifest.json` records input hashes, exact edits, kernel symbols and memory intervals. The linker rejects any resident image whose BSS crosses the private window. `nm -u build/kernel.elf` must remain empty.

`report_schema.json` defines the 328-byte version2 kernel report (version1 used808 bytes), file-log records, phase values and error families. The kernel report address is build-dependent; resolve `_twc_kernel_report` from `payload_manifest.json` or `build/kernel.elf`. The bootstrap report remains at `0x002fe000`. Mednafen’s saved Work RAM words must be converted back to SH big-endian byte order before reading either report.

For the default build, the expected first stop is original service `0x06000628`, with original JSR at `0x0600402e`, return address `0x06004032`, kernel phase 255, reset disabled and no native filesystem calls. This is a test criterion, not a claim that an emulator capture has passed. Reset-enabled builds must be evaluated against their actual next stop and exact image hashes; reaching a later trap is progress through original code, not gameplay completion.

## Captured checkpoints

The image in `snapshots/default628` was captured in `evidence/run01`: the original startup reached the expected `0x628` controlled stop. The parent’s independent state inspection confirmed the complete-copy checksum and identical before/after retained-retail hashes.

The image in `snapshots/reset_only` was captured in `evidence/run02`: the reset shim returned zero once, the original filesystem initializer invoked the native CD initializer successfully, and original code then called unresolved service `0x610` at `0x0605e780` (return `0x0605e784`). The report records native game GBR `0x060ffc00`, VBR `0x06000000`, and no resource reads yet. The emulator exited cleanly, and its input image hashes were unchanged. `observed.json` is the implementer’s decoded observation; an independent verification remains distinct.

The image in `snapshots/native_input` was captured in `evidence/run03`. The original engine completed nine native input/credit/clock ticks, including six real neutral digital-pad samples and three busy-command skips, then reached backup service `0x63c` at `0x06004a9a` (return `0x06004a9e`). Both input states and the frame state reported no error, the native clock reached9, the source-derived credit cap was24, and no resource reads had begun. Independent validation passed15 checks against the frozen image, live resident bytes and patched original program. This checkpoint verifies neutral sampling; button, coin and start actions were not exercised in this run.

The current image may be a later build. Always pair a run with its snapshot and `run.json` hashes; the latest `payload_manifest.json` must not be used to decode a previous kernel’s shifted report address. `inspect_state.py --manifest snapshots/reset_only/payload_manifest.json` supports that explicit pairing.
