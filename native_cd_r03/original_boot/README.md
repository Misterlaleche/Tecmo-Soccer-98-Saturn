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

`--native-backup` requires native input. It binds `0x63c`, `0x644` and `0x674` to a bounded volatile score/statistics store and `0x640` to the same native frame clock used by `0x610`. The store has512 score bytes,32 selected-game statistics bytes, elapsed time and an error word. Arcade backup addresses are opaque tokens translated by the accessor; they are never dereferenced as Saturn pointers. Fresh score bytes are zero and deliberately fail the original checksum, allowing the original game to clear the block and install its own defaults. Invalid modes, slots or bounds terminate with a recorded error. No physical save RAM is written, and this is not persistent saving. Without `--timing-begin`, the additional `0x688` path remains a controlled trap; the optional begin subset is described below.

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

The native `0x660`, `0x668`, and `0x66c` leaves retain their verified instruction behavior, including registers that the original caller expects to survive. The default diagnostic profile uses small wrappers to increment separate counters without changing those leaf inputs or the original return address. The compact profile binds the same verified leaves directly and omits their counters. The queue-pop service returns zero only for the proven empty-queue condition. Other unresolved services capture their original slot, return PC, inferred call PC, arguments, SR, SP, GBR and VBR, then stop with interrupts masked.

The optional reset shim uses the audited retail BIOS’s own vector tables and services to remove the bootstrap’s callbacks, resets the relevant SH-2/SCU state, and uses Saturn `SNDOFF` rather than arcade PDR2 wiring. It verifies required resident entry points. A nonzero result records the exact error and stops. It does not provide the arcade input, credit, event, or callback publisher.

The filesystem replacements retain the observed busy-byte write at `0x0607931c`. They accept the original name/destination arguments and ignore R6. Bounds come from the containing physical RAM/VRAM region. A missing file, invalid pointer, capacity violation, timeout or failed CD operation records an error and stops. Each successful file read records full-file FNV, size, destination, LBA, caller and backend counters. There is no GFS use after takeover.

## Evidence

`build_report.json` identifies the exact compiled and mastered images. `disc_verification.json` checks sector encoding and file contents independently. `payload_manifest.json` records input hashes, exact edits, kernel symbols and memory intervals. The linker rejects any resident image whose BSS crosses the private window. `nm -u build/kernel.elf` must remain empty.

`report_schema.json` defines four supported layouts: version1 has808 bytes and16 file records, version2 has328 bytes and4 records, and compact versions3/4 have208 bytes and1 record. Their first168 bytes share offsets. Versions3/4 omit the separate leaf-call counters. Only while a version3/4 report is nonterminal, offset64 is the successful RTC I/O rebase count. Version4 additionally uses offset68 for pending START bits0x10/0x20. Terminal reports treat both words as trap fields, never counters or pending input. The kernel report address is build-dependent; resolve `_twc_kernel_report` from `payload_manifest.json` or `build/kernel.elf`. The bootstrap report remains at `0x002fe000`. Mednafen’s saved Work RAM words must be converted back to SH big-endian byte order before reading either report.

For the default build, the expected first stop is original service `0x06000628`, with original JSR at `0x0600402e`, return address `0x06004032`, kernel phase 255, reset disabled and no native filesystem calls. This is a test criterion, not a claim that an emulator capture has passed. Reset-enabled builds must be evaluated against their actual next stop and exact image hashes; reaching a later trap is progress through original code, not gameplay completion.

## Captured checkpoints

The image in `snapshots/default628` was captured in `evidence/run01`: the original startup reached the expected `0x628` controlled stop. The parent’s independent state inspection confirmed the complete-copy checksum and identical before/after retained-retail hashes.

The image in `snapshots/reset_only` was captured in `evidence/run02`: the reset shim returned zero once, the original filesystem initializer invoked the native CD initializer successfully, and original code then called unresolved service `0x610` at `0x0605e780` (return `0x0605e784`). The report records native game GBR `0x060ffc00`, VBR `0x06000000`, and no resource reads yet. The emulator exited cleanly, and its input image hashes were unchanged. `observed.json` is the implementer’s decoded observation; an independent verification remains distinct.

The image in `snapshots/native_input` was captured in `evidence/run03`. The original engine completed nine native input/credit/clock ticks, including six real neutral digital-pad samples and three busy-command skips, then reached backup service `0x63c` at `0x06004a9a` (return `0x06004a9e`). Both input states and the frame state reported no error, the native clock reached9, the source-derived credit cap was24, and no resource reads had begun. Independent validation passed15 checks against the frozen image, live resident bytes and patched original program. This checkpoint verifies neutral sampling; button, coin and start actions were not exercised in this run.

The current image may be a later build. Always pair a run with its snapshot and `run.json` hashes; the latest `payload_manifest.json` must not be used to decode a previous kernel’s shifted report address. `inspect_state.py --manifest snapshots/reset_only/payload_manifest.json` supports that explicit pairing.

### Native backup and later original-engine execution

Runs04–07 used the same frozen native-backup image, with BIN SHA-256 `2c4d5af306dd7cc3e97474944531c2d7d2cd2473df8ad6185f70fe2ff8fe62b0`. This build has59 explicit program patches, no compiler diagnostics, and resident end `0x06003cdc`, leaving36 bytes before the unchanged private-window boundary. The backup wrappers share their error handler; optional backup-only call counters were omitted to fit. The optional `0x688` implementation is present in the component source but remains unreferenced/unbound in this image.

| Run / requested wall-time budget | Observed result |
| --- | --- |
| `run04` /25 seconds | Original score initialization advanced with no backup error. The32-byte statistics record contains `1a01` followed by30 zero bytes. The CAPA table read completed with its expected checksum, the original table parser returned, and `SG_DRV.DAT` loaded completely. A subsequent sound-bank read was still in progress. Native input/clock updates continued without error. |
| `run05` /50 seconds | Seven file reads completed, including original protected-reader paths for `TECMO.DAT` (56,980 bytes, FNV `5797cf22`) and `TITLE_W.BIN` (315,936 bytes, FNV `70595bdd`). Native ticks reached1,842 without an adapter error. A later `SE_05.BIN` read was in progress, demonstrating continued CD throughput. Sound-control commands had returned the expected `SNDOFF`/`SNDON` responses; audio output was not tested. |
| `run07` /70 seconds | Seventeen file reads completed; recent completed files include `SORA0.DAT`, `TEXGK1.DAT`, and `TEXSTDM1.DAT`. The engine was looking up/loading `STDM1.DAT`. All9,048 immutable resident-image bytes still matched the build. Native ticks reached3,033; no adapter error or controlled trap was recorded. Master PC was `0x06001b1e` in the CD wait, and slave PC was `0x06062bd2` with its expected stack. This is the latest intact capture, not a stable-gameplay verdict. |
| `run06` /100 seconds | A real failure occurred: the resident report was destroyed,8,517 resident-image bytes differed, and both CPUs had entered invalid execution with displaced stacks. The emulator still exited cleanly and the disc hashes remained unchanged. This capture does not establish a working game loop. |

Independent validation passed13 checks each for runs04,05 and07; their `independent_validation.json` files accompany the run observations. The original engine’s logo/title resource loading is established here. A successful original-engine visual/control/gameplay test is not claimed.

The source-backed failure analysis is in `../boot_analysis/rtc_guard/diagnosis.json`, with reproducible extraction in `diagnose.py` and bounded original-code disassembly in `source_disassembly.txt`. The original RTC guard waits while seconds are unchanged, then accepts only the same or next ten-second interval, with its documented wrap. In intact run07, its suspended coroutine retained BCD seconds `31` while the current status record contained `54`; that comparison selects the original callback that clears both work-RAM banks. Run06 also retains evidence of the corresponding slave DMA configuration and subsequent exception corruption. The exact first violating transition in the separate100-second run was not captured. Long synchronous CD loading is a source-supported cause candidate, not an isolated causal experiment.

Those baseline captures were preserved before any RTC-guard change. Their original image, source, observations and failure remain available as a separate checkpoint.

### Exact RTC rejection and checked I/O observation policy

`--rtc-guard-trace` adds one hash-gated literal change at original raw offset `0x36ca8`. Its sole audited `MOV.L` reference at `0x06036b80` normally loads the slave-callback submitter. The diagnostic substitutes the existing unused `0x630` trap stub. The original RTC comparison and rejection instructions remain unchanged. A `0x630` report in this profile is a diagnostic alias, not an observed call to a BIOS service of that number.

The frozen image in `snapshots/rtc_reject_trace` was captured in `evidence/run08`. It stopped at original rejection call `0x06036bcc`, return `0x06036bd0`, with saved old BCD seconds `45` and current seconds `22`. The arguments still identified the original whole-RAM wipe callback. All9,048 resident-image bytes were intact and the slave retained its healthy stack. Twenty-four resource reads and both table reads had completed. The independent generic verifier passed15 checks and the RTC-specific verifier passed14. A brief resumed capture in `evidence/run08_video` showed the original engine displaying “S. AMERICA” and “CREDIT 0”; it does not establish a playable match or tested audio.

`--rtc-io-rebase` requires the complete native-backup profile and enables compact diagnostics. It adds a source-verified observation boundary around each successful synchronous ordinary/protected file read. Immediately before ISO lookup, a read-only helper checks the exact suspended guard coroutine, saved continuation, stack identity, RTC pointer, valid full BCD words and the original entry-side acceptance predicate. Only after the same file read and its FNV calculation succeed can a second helper replace that coroutine's unchanged saved seconds with the valid current seconds. Failed reads terminate before the second helper. No other game state is modified by this helper.

This is an explicit policy that loading time may end one RTC observation interval. It does not measure forward elapsed time or distinguish a backwards RTC adjustment during a read from a minute wrap. The original guard still runs outside the checked read boundary; the diagnostic rejection stop remains enabled for the adapted experiment. The separate ACCT/CAPA table adapter does not use this helper, so a later rejection around that path remains possible.

The first adapted build has kernel SHA-256 `ef36229a2578b464c06397bf67c476287793a4ed0b8d8178ff8c6985914e1282` and BIN SHA-256 `583541372f92c55d0bc1a1b3de4dcc0fe690b565f96c9c486ab7ce1556061ba6`. It ends at `0x06003ce8`, leaving24 bytes before the unchanged private window. The version3 report is at `0x060030ec`. Compilation and disc checks passed; independent disassembly review confirmed the begin call precedes lookup, the stack-local cookie survives, and the end call is reachable only after successful read/FNV completion. That review is recorded in `../boot_analysis/rtc_guard/integration_review.json`.

`evidence/run09` captured this exact adapted image for110 seconds. The emulator exited cleanly and both BIN/ISO hashes remained unchanged. The report was intact at phase5, with no error or trap:38 completed file reads (36 ordinary,2 protected) and33 checked RTC rebases. The most recent file was `REPLAY13.DAT`,89,856 bytes with full-file FNV `ee6fbe35`. Native input/frame updates reached5,436, the native clock reached5,451, and input, backup and game-adapter errors were zero. The master was at original PC `0x0605ede6`, with original PR `0x0605edde` and stack `0x060ffafc`.

The independent RTC-progress verifier passed13 checks, and the generic resident verifier passed13. They verified the live resident image, patched original program, continued successful reads and the still-identifiable original guard. Both CAPA and ACCT table reads completed in this run, including the unwrapped224-KiB ACCT boundary. This observation supports continued execution through that boundary for this run; it does not add a guard-rebase wrapper to table I/O or prove that all future timing scenarios are covered. A playable match, controller transactions and audio output remain separate tests.

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000 --rtc-guard-trace --rtc-io-rebase
```

### START retention profile

`--start-edge-latch` requires native input and enables compact report version4. The native VBlank service retains each fresh P1/P2 START press from the existing private input publisher. A ten-byte, hash-gated patch replaces only the original input snapshot's epilogue at `0x060044e6`. Its resident tail restores the same remaining R11–R14 stack words, then transfers to a small consumer that preserves PR, GBR and the full entry SR. Under a brief interrupt mask, the consumer replaces only the game's two START bits from the pending presses and acknowledges them. All other snapshot bits remain unchanged. Replacing the old START bits, rather than ORing them, suppresses a delayed SGL copy of a press already delivered through this adapter.

The pending word aliases report offset68, so it consumes no new BSS. P1 uses pending bit0x10 and game bit0x08000000; P2 uses pending bit0x20 and game bit0x00000800. Multiple same-player presses before a snapshot coalesce to one pending bit. This is a bounded START adaptation, not a queue of arbitrary controller events; credit processing and the other controls retain their existing paths. The producer runs exactly once after a successful native bridge tick, including the tick's normal refresh of the private press record.

To make room, each controlled-stop stub now has a named, independently discardable section. Only unresolved slots are initialized with stubs. The complete native profile retains `0x630` and `0x688`, with the unchanged shared reporter; older build profiles retain their required slots. Six isolated links verified the exact sets10/9/8/6/2/2, every encoded branch target, and reporter instruction identity. The current manifest records `trap_stub_layout: named_gc` and the retained stub addresses. The RTC rejection diagnostic targets `_twc_trap_630` explicitly; legacy indexed layouts remain supported by the preparer.

The START component passed310 host assertions in15 cases, including the delayed-SGL duplicate regression, and an independent SH2 ABI review. The final linked producer, consumer and tail bytes exactly match the audited native test link. `start_edges/integration_verification.json` records12 static integration checks, including success-only producer placement, the report alias, resident bounds and the exact retained trap set. These source/build checks do not by themselves establish that the original game accepted a START action.

The first integrated build has BIN SHA-256 `9296aa20830fcba87d4d54bdf5105aef29fa91d86982a3ebe5b315e1b3728458` and kernel SHA-256 `c531c98eed5b0589940a83723a1ace2e6499bffb92fe40d3c471beb6008bcb75`. Its9,196-byte initialized kernel and total resident end `0x06003ce8` leave24 bytes before the same private-window boundary. Version4 report address is `0x060030ec`; pending START alias is `0x06003130`. There are61 documented original-program patches. A changed kernel requires a fresh boot; an earlier RTC-only state is not a valid starting checkpoint for this image.

`evidence/run13` is a fresh180-second capture of that image with a validated host SDL schedule: one coin press/release followed by one START press/release through Mednafen's normal input path. The native state records one processed coin, one awarded credit and one accepted P1 start, leaving zero credits. The original engine then reached unresolved timing service `0x06000688`, called at `0x0600589c` with command R4=0 and return `0x060058a0`. This is a deliberate controlled stop with error0 after57 completed reads, not a crash or a playable-match result. The most recent file was `MOJI26.BIN`,37,492 bytes. Native input/frame updates reached7,687; input, backup and table/sound adapter errors remained zero.

The generic independent verifier passed for this exact disc and state. The active-progress criterion correctly fails because the captured phase is255 at the newly reached service boundary. Since the terminal trap overwrote offsets64 and68 with register values, neither is interpreted as an RTC count or pending START word in this capture. The accepted original-engine start is established; implementing the observed timing operation is the next separate dependency.

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000 --rtc-guard-trace --rtc-io-rebase --start-edge-latch
```

### Timestamp begin service and original team selection

`--timing-begin` requires native backup and binds the observed `0x688` begin selectors00,10 and11. They write the same canonical native frame clock to the global, P1 or P2 timestamp respectively, then set the original dirty byte. The service checks the fresh slot-0 policy and uses the existing backup error word. Invalid slots and every other selector still tail-jump to the retained `0x688` controlled stop with the original command and return address intact. Finish selectors01/20/21, elapsed-time accumulation and optional start/continue statistics are not supplied by this subset.

The two linker aliases consume no additional RAM: `_twc_timing_clock` is frame-state offset36, and `_twc_timing_backup_error` is backup-state offset548. The timestamp destinations remain private-window offsets0x240,0x230 and0x234. Values retain the original clock units; no conversion to seconds is assumed. The component passed156 reference checks covering supported selectors, unsupported selectors and invalid slots, plus independent SH2 ABI review.

Two duplicate helpers were consolidated to fit the92-byte service. The reset/sound finite SMPC wait remains byte-identical, with unchanged timeout and return behavior. The shared big-endian reader remains four volatile byte loads and requires no alignment. No report or state fields were removed. The combined change saved108 bytes before adding the service; the modified input and bridge sources passed their existing362-check and128-assertion suites. The independent final linked review passed42 checks.

The first timestamp-enabled image has BIN SHA-256 `c18ce57330d462b44870abf3971b67f8c1f112648d5c4869286955b07d982c08` and kernel SHA-256 `78ed6d24bf4f8175a36fb96a79da35c4a3dc293c82706bf1e703c36697445493`. The initialized kernel is9,180 bytes, and the total resident end is `0x06003cd8`, leaving40 bytes before the unchanged private window. The report remains version4/208 but moves to `0x060030dc`; all addresses must be resolved from this build's manifest. The original program still has61 documented patches.

The fresh180-second `evidence/run14` capture used the same real SDL coin/START schedule. It completed68 resource reads with phase5, no controlled trap and no adapter error. The original start transaction remained accepted. The global and P1 timestamp cells both contain7,710; P2 remains zero, and the later canonical clock reads9,654. The independent timing inspector passed15 integrity checks plus the two required begin effects. Separate input verification passed18 integrity checks plus seven START-acceptance checks.

The resumed `evidence/run14_video` capture showed the original **TEAM SELECT** screen with **BRA** highlighted, countdown12 and CREDIT0. Continuity was verified across70 captured frames, with native frame count advancing9,627→9,697 and the same68 completed reads. This establishes visible original team selection after an accepted start. It does not establish a played match or tested audio.

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000 --rtc-guard-trace --rtc-io-rebase \
  --start-edge-latch --timing-begin
```

The measurement-only `prototypes/full_timing_build` links the existing complete timing implementation to quantify the remaining cost. It exceeds the resident reservation by280 bytes and is rejected by the unchanged linker assertion. It is not a runnable image and has not replaced the successful begin-only disc.

### Native sampling before INTBACK

The team-selection checkpoint exposed a separate input failure: directions and
confirm did not act. In both resumed captures and the fresh, uninterrupted
`evidence/run15`, native pad samples stayed at 3,681 while busy skips advanced.
Run15 recorded 9,630 native frames and 5,949 busy skips after the scheduled
direction and confirm events. The saved SMPC command was INTBACK, in its normal
wait for VBlank to end. This is evidence of a sampling-phase conflict, rather
than evidence that the SMPC acknowledgement protocol itself stopped.

The original VBlank calls SGL `0x0605dd14`, which can submit the next INTBACK,
before calling native service `610`. The native reader correctly refuses direct
port ownership while SF is set. With INTBACK submitted every frame, that order
can prevent every new direct sample. `--input-before-intback` requires
`--native-input` and moves the existing `610` call earlier within the same
VBlank. It does not remove the busy check, change controller decoding, add a
second poll, or change the original INTBACK handlers.

One exact-source patch replaces the 60-byte span
`[0x0605e748,0x0605e784)`. The native call now returns to `0x0605e750`. The
original condition and SH2 FRT wait move eight bytes without changing their
branch opcodes, timer anchor or threshold. The branch that omits SGL still
reaches the existing callback; native `610` runs exactly once on either path.
SGL and the callback retain their relative order. The outer interrupt frame and
epilogue remain unchanged. The callback observed in the baseline captures is
the original `RTS/NOP` function; arbitrary future callback substitutions and
physical Saturn timing have not been validated by this source audit.

The manifest retains the original-source XREF for literal cell `0x0605e928`
and separately records its live reference at `0x0605e748` with opcode `d077`.
The SGL literal remains at `0x0605e904`, loaded by `d062` at `0x0605e778`.
There are now 62 documented program patches. No C code or resident allocation
is added: the kernel SHA-256 remains
`78ed6d24bf4f8175a36fb96a79da35c4a3dc293c82706bf1e703c36697445493`,
with 9,180 initialized bytes, end `0x06003cd8`, and 40 bytes free. Report
version4/208 and all kernel symbol addresses are unchanged.

The proposal passed 20 static construction checks. Independent reviews passed
19 ownership/literal checks and 512 adversarial instruction-model cases, with
three unsafe mutations rejected. These checks cover both paths, live scratch
registers, T/SR handling, exact target loads and full outer-frame restoration;
they are not emulator or hardware execution. The preparer also reproduces the
previous program exactly with the new option disabled and rejects the option
without native input.

The first reordered build has BIN SHA-256
`145c51c51db1e7d8bbafcd4c1343e3f9ae6b9c517192bf6efc08799abdc07d49`
and PROGRAM SHA-256
`f02e3e0f48e499c8b11a32a7914c0eeb185f52dffb771e49984492dad48e95a9`.
Compilation produced no diagnostics, and all 8,162 disc sectors passed the
structural, payload, EDC and ECC checks. The only program difference from the
frozen timing-enabled build is the declared 60-byte span. A fresh boot is
required to test this change; a state containing the previous program is not a
valid continuation for the reordered image. Runtime input recovery remains a
separate observation to be recorded after that test.

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000 --rtc-guard-trace --rtc-io-rebase \
  --start-edge-latch --timing-begin --input-before-intback
```

The isolated proposal, preparer comparison and integration checks are retained
in `prototypes/input_phase`. Independent reviews are under
`../boot_analysis/input_injection` and `../boot_analysis/rtc_guard`.

### Actual match and the next timing boundary

The reordered `145c51c5…07d49` image subsequently passed a fresh native run with
9,631 frames, 9,631 pad samples and zero busy skips. Its 68 completed file reads,
63 checked RTC updates, live reordered instructions and resident bytes all
passed independent verification. A confirm press during a synchronous texture
load could still be lost by the original one-frame action path; a separate
confirm delivered before the menu timeout was accepted. The optional A/B/C
retention prototype was not included in this image.

Later captures of that same image reached the original match. `run20_video`
showed JPN versus SCO, score 0–0, TIME77 and player1 with the ball, after 93
completed loads and 88 checked RTC updates. The later end-of-play transition
reached `run25` with 103 loads and an intact resident kernel, then deliberately
stopped at service688 command20. The original call was `0x06005d64`, with return
address `0x06005d68`. This new boundary, rather than a general assumption about
all possible game flows, motivates the complete timing service below. These
captures are preserved in the separate input-order checkpoint. They do not
establish tested audio, physical Saturn behavior, or every match/game mode.

### Temporary initialization and complete timing service

`--transient-boot` moves only the existing one-shot `twc_kernel_boot` body into
the checked TRANSFER page. A 12-byte resident stub remains at `0x06000d00` and
jumps to the body at `0x002ff054`, after the unchanged 84-byte transition. The
body initializes the same resident state and services and makes its existing
nonreturning jump to original entry `0x06004000`. Every continuing service stays
resident. The BIOS reservation, private window at `0x06003d00`, original program
destination, staging order and private bootstrap stack remain unchanged.

The linker emits one ELF containing the high-RAM kernel and low-RAM transfer
section. The builder exports `.text`/`.data` and `.transfer` separately. Payload
preparation checks the resident jump, complete body extent, original transition
prefix, exact ELF section bytes and both memory limits before writing CD files.
The loader verifies the whole TRANSFER size and FNV before takeover. Its new
size is 536 bytes; an old 84-byte TRANSFER is rejected for this profile.

This reclaims 440 resident bytes. `--timing-full` then binds the existing,
source-verified `twc_backup_timing` through a small wrapper. It supports selectors
00/01/10/11/20/21, requires native backup, and is mutually exclusive with
`--timing-begin`. The complete current profile fits only with the recovered
space; the unchanged linker assertion still rejects a configuration that exceeds
`0x06003d00`. Smaller valid legacy configurations are not required to choose the
transient layout. With both new flags omitted, the previous layout and timing
choices remain available.

Begin selectors retain their timestamp behavior. Player finish selectors20/21
accumulate the unsigned difference from the corresponding timestamp and update
the selected record's maximum and minimum. The minimum's zero value means
unset. Selector01 accounts for the separate global session interval. The
implementation preserves the BIOS's exact bit31-based overflow rule and uses
byte-wise big-endian reads/writes for the unaligned packed statistics fields.
It sets the existing dirty flag and retains explicit invalid-slot/command
failures. The error wrapper restores the original command and return address
before tail-jumping to the existing688 trap. Optional start/continue statistics
accounting is not enabled by this change.

The first combined build has BIN SHA256
`65a49777bb5012ba475318fac1f314c86d289f8469f52a9a380d7af95f5344cf`,
kernel SHA256
`37156de7313be88cc4c46a7cd00377aa17152ff4a026bb27f503efae3431bf41`,
and TRANSFER SHA256
`ae36fed6a2103eb7af84fc687d724e2423a4ab8d80b03da7753b33ef6d338072`.
The initialized resident image is 9,060 bytes; its total allocation ends at
`0x06003c60`, leaving 160 bytes before the private window. The report remains
version4/208 and START-only, now at `0x06003064`. Use this build's manifest for
all addresses; the old state snapshots contain incompatible resident addresses.
The original program retains 62 declared patches and the same 234 resources.

Ten option checks and seven real-ELF export/mutation checks pass. An isolated
legacy regression proves that the former timing-begin kernel still has exact
SHA256 `78ed6d24…45493`, the legacy transition remains exact, and the default
old/new profiles are byte-identical. The oversized full profile is rejected by
the resident-limit assertion. Independent prototype review passed 26 checks for
relocation, lifetime and the conservative 60-byte initialization stack bound.
The full build produced no compiler diagnostics and passed all nine disc checks.
The independent final integrated review passed26 checks of the actual BIN/ISO,
all raw-sector payloads, the three boot files, regenerated original-program
patches, resource identities and compiled loader arguments/checksums. A separate
instruction model passed128 cases for the actual full-service wrapper, including
preserved command/caller registers on the error tail. The reports are
`../boot_analysis/rtc_guard/transient_full_integration_review.json` and
`../boot_analysis/rtc_guard/timing_full_wrapper_integrated_review.json`.
These are source/build results; a new native boot must establish execution of
the combined profile.

```sh
python3 native_cd_r03/original_boot/build_original.py \
  --retail-handoff --game-adapters --native-input --native-backup \
  --region-word 0x4000 --rtc-guard-trace --rtc-io-rebase \
  --start-edge-latch --timing-full --transient-boot --input-before-intback
```

The exact measurements, old-profile comparisons, stack bound and integration
ledger are in `prototypes/boot_transfer`. The source and captured-command
contract for finish timing are in
`../boot_analysis/native_backup/timing_close_contract`. A fresh boot is required;
resuming the previous image's state cannot validate the new layout.
