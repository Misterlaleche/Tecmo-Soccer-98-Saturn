# Native LOADING scope audit — implementation proposal

## Identity and scope

Original EPR SHA-256: `01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c`. Read-only source and existing frozen M/J evidence. No emulator was launched and no production files were edited. This report establishes native boundaries; it does not claim that the proposed new renderer has passed runtime or physical hardware acceptance.

Required visible scope: initial loading before the first Tecmo logo, and preparation of an actual match after VIEW confirmation or a direct two-player/next-round route. Exclude title/attract, selector, VIEW preload and interactive VIEW, result screens, and generic fades.

## Recommended compact ownership signal

Use one resident word: OFF / BOOT / PREMATCH. Scope grants permission; full native black and the existing VBlank/SGL/paused/options/trap guards still determine whether drawing is safe. A read in progress, an old file caller, or black alone must never grant permission.

A single wrapper around original `0603c7e0(mode)`, installed only at the four pointer pools below, can manage the match permission:

- `mode == 1` or `mode == 2`: clear PREMATCH before forwarding the original call. This resets on selector, next-round VS, VIEW preload, and join restarts.
- `mode == 0`: grant PREMATCH only when scene `060792a5 == 5` and either player mask `06097148 == 3` or retained VIEW choice `06079308 != 0`. Otherwise clear PREMATCH. Forward the original argument and call without changing native setup.
- The scoped consumers ignore the return value R0. The live helper at `6d50` also serves scene3/4 demos, so retain the scene5 condition.
- For the first one-player VIEW confirmation, set PREMATCH immediately before its `a19c` call through pointer `890c`. This is after the choice write at `88ac` and before the fade. A tail wrapper preserves all native arguments, including the fifth stack argument16. Do not hook the generic fade routine.

Once a permitted overlay has actually been shown, the first native fade-in (`black == false`) closes that permission and restores current native register shadows. Do not clear an armed PREMATCH merely because the start of its fade-out is not yet black. Also clear PREMATCH on leaving scene5. Use the mode1/2 resets above to cover an interrupted VIEW transition returning to selection.

### Exact pointer preimages and all original MOV.L consumers

| Pointer address | Original bytes | Consumers | Meaning |
|---|---|---|---|
| `06006d78` | `0603c7e0` | `06006c84`, `06006d50` | Mode0 preparation; 6c84 belongs to retired statistics. |
| `06008068` | `0603c7e0` | `06007f96`, `0600802a` | Mode2 VIEW preload; mode0 after confirmed VIEW. |
| `060082c8` | `0603c7e0` | `060081fc` | Mode1 before the next-round VS presentation. |
| `060084f0` | `0603c7e0` | `06008400` | Mode1 before team selection; also the join restart target. |
| `0600890c` | `0600a19c` | `060088c0` | Native a19c transition after VIEW has accepted its result. |

`6d78` is not an originally private literal: consumer6c84 is inside the removed statistics routine. The existing prepared-code proof must remain: original `582a..5830` is `d387430b0009`, replaced by `000900090009` in the console build. Original inventory found no additional MOV.L consumers of these five pools.

## Native boundaries and proof

| Flow | Positive boundary | End / exclusion |
|---|---|---|
| Initial boot → Tecmo | Keep the existing first-read/SGL-safe boot activation as a one-shot BOOT permission. | `6b58` is Tecmo, writes scene0 at6b70, calls511e at6b78.511e reads TECMO.DAT at512c, imports it, then creates task0 entry5270 via515c/5162. The first Tecmo fade-in is6b7e→a0e0(15). Close BOOT at that first fade-in; task0 live/entry5270 is an exact reinforcing marker. Never re-arm for later title/attract loads. |
| Team confirm → VIEW preload | Do not grant PREMATCH for fresh one-player mode0 at6d50:79308 is still0. | `85a4→6d4e` loads MSG_IN/FIELD/SORA/GK/stadium before `85a8→7f62`. `7f92` loads CEL_VIEW;7f98 invokes mode2 for MSG_VIEW;7fb2 creates task2=86f4. These are preloads for a screen that still asks the user for a view. |
| Interactive VIEW | No permission. | Task2=86f4; audio at8708 returns870c before input loop8808..889e. A/ B/ C edge or timeout exits the loop. The stale870c caller does not mean confirmation. |
| Confirmed VIEW → match | At88ac the selected camera value34..37 is stored to79308. Pointer890c is used at88c2 only after that store. | After a19c(16),88c8 performs native15-frame fade/wait and88e4 retires task2. Parent8006 waits for task2 death, then801c a19c(16),8022 wait15,802c mode0 and8032 native setup. Permission continues through final audio/BG/CEL_IN/MOTION loads and closes at the first field fade-in. |
| Direct two-player selector → match | After the selector/VS task2=85e6 finishes,859a retires renderer3,85a4 calls6d4e with player mask3. Grant mode0 here. | `7f7a` sees mask3 and7f80 skips VIEW directly to809e. Then85c0 audio0 and85cc→6db0 load final field data. `5b86→6810` creates match task2=D114. |
| Subsequent rounds | Coordinator60b2→81ee; after the next VS display,8394→6d4e is the positive mode0 boundary with retained79308. | This path creates only task3=7f3c, not task2. Thus task2 remains retired D114.8398→7f62 skips VIEW when79308 is retained;83b4→6db0 finishes assets. A gate limited to retired85e6/86f4 misses this route. |

All original calls to6d4e: direct BSR6934 (scene4 attract), direct BSR6a22 (scene3 demo), pointer83dc consumed8392→call8394 (next round), pointer8634 consumed85a2→call85a4 (selector/VS complete). The four-pool mode wrapper includes the first two only through6d50, hence the explicit scene5 guard. Alternative: wrap only83dc/8634 with the same player/choice predicate, but then separate restart-reset hooks are still necessary.

### Exact instruction guards for these conclusions

| Address / byte length | Original bytes | Role |
|---|---|---|
| `06005ab6` / 8 | `d17dd37d21d023d0` | Clear79308 at new-game session initialization |
| `06006d50` / 8 | `d309430be400b140` | Shared mode0 call then native setup |
| `06007f72` / 32 | `d53ad33a6031600d88038b02e134a08d2510d0376400624c22288901a0850009` | Two-player and retained-view bypass before VIEW preload |
| `06007f96` / 6 | `d334430be402` | VIEW mode2 call |
| `0600802a` / 12 | `d30f430be400d219420be400` | Post-VIEW mode0 and setup |
| `060081fc` / 6 | `d332430be401` | Next-round mode1 reset boundary |
| `06008400` / 6 | `d23b420be401` | Selector/join-restart mode1 reset boundary |
| `060088a4` / 10 | `d2187e342de063d02230` | Publish selected view to79308 |
| `060088be` / 14 | `2f26d312430b6463d212420be40f` | Chosen VIEW transition, fifth argument16 and native15 wait |
| `0600838a` / 18 | `4c0be4034d0be40fd312430b0009bde30009` | Next-round VS end before6d4e |
| `0600859a` / 18 | `4d0be403bc360009d224420b0009bcdb0009` | Selector/VS end before6d4e and7f62 |
| `060085b8` / 6 | `e203af212c21` | Join restart to8400 |
| `0600511e` / 18 | `2fe62fd64f22d61fd520d420d321430b0009` | TECMO.DAT load entry |
| `0600515c` / 10 | `d51b4f266df6432b6ef6` | Create task0=5270 via pointer51cc |
| `06006b70` / 18 | `23d0420be408d333430b0009d232420be40f` | Tecmo load then first fade-in |

## Existing evidence cross-check

- Frozen M MCA: `m_select` has task2=85e6 and79308=0; `m_confirm` has task2=86f4 live and79308=0; `m_match` has task2=D114 and79308=34.
- M `m_p2_join` and `m_p2_selector_start` keep79308=34 from the previous one-player match while task2=85e6 remains live. Thus the retained choice by itself is not a scope signal. The mode1 restart reset is essential.
- M confirmation trace: seq24 MSG_IN begins frame2482 with retired85e6/player1; field/sky/GK/stadium reads follow; CEL_VIEW seq30 starts2582, MSG_VIEW seq31 starts2601, audio starts2610. All remain outside the requested scope. The last audio return870c appears before interactive VIEW.
- J final VIEW trace: task2=86f4 waits at PR8892; it enters the final transition by frame3160. Native fade reaches full black at3190 while task2 is still live, then retirement is first observed3191; first MSG_IN is3209. All through3190..3208 the old completed record is SE_06.SEQ/caller870c. A retired-task-only gate starts one observed frame late; caller870c alone also permits the earlier interactive/preload contexts.
- J trace enters match task2=D114 by frame3723 with native offsets273 (already fading in), after final MSG_IN, SG_DRV, SE_00.BIN/SEQ, both BG_TM, CEL_IN and MOTION reads. These are asynchronous native-frame brackets, not instruction timestamps.

Evidence paths: `work/m_select_live.jsonl`, `work/m_confirm_live.jsonl`, `work/j_match_trace_live.jsonl`; the listed M MCA files are covered by the final independent M chain audit. New N scope behavior still requires its own same-build captures.

## One-word memory ownership

In frozen M, `_twc_console_runtime_state` occupies `002f6fcc..002f6fec` (32 bytes); `_console_runtime_end=002f6fec`, reservation limit002f7000. Add the ownership word through the existing runtime BSS/linker, not by writing a hard-coded spare address: a four-byte increase would leave16 bytes if code size were unchanged. Runtime BSS initialization and state-layout tests must follow the new size. Kernel BSS ends06003cf4 with12 bytes spare, but no reason to consume that tighter region.

Do not use shared CD/pause scratch002ff000 or the selector-only kit-cache metadata: neither has the required permanent boot/match lifetime. The audited runtime reservation already supplies the appropriate lifetime.

## Concrete risks to preserve in implementation/tests

1. A P2 join can be detected by the VIEW parent while the child is fading after88ac:7fdc kills task2,7ff8 calls6e34, then85b8 returns to8400. Clear PREMATCH at mode1 before new selector loading; do not wait for new task2 creation.
2. Do not use s->active as permission to survive arbitrary future fades. It is only a rendering flag within an explicitly owned phase.
3. Scope must not be re-armed by every read, by stale870c/51f8, or by scene5 alone. Mode1/2 reset even when79308 is retained.
4. Preserve original a19c arguments and its fifth stack parameter; a tail wrapper is sufficient and avoids changing native transition timing.
5. Retain native masks, SGL readiness, VBlank, current-shadow restoration and no-CRAM policy. Ownership narrows permission, not hardware safety.
6. Test first boot/first Tecmo fade, attract/title fades, fresh one-player selector/pre-VIEW/interactive VIEW, confirmed VIEW, direct2P, the interrupted-VIEW join restart, and retained-view next-round routing. Host boundary tests can prove routing; actual screenshots must establish visible scope on the new immutable build.

## ABI confirmation for the two wrappers

`0603c7e0` takes its single mode in R4: `3c7f6 MOV R4,R12`; `3c7fa EXTU.B R12,R0`. It interprets the low unsigned byte. The audited live callers supply0,1,2 and do not consume R0 after return (6d56 sets R4 for another call;7f9c starts the next call;8030 starts the next call;8202 and8406 start the next calls). An `unsigned mode` C parameter and a void call-through are suitable for these scoped consumers; preserve the original argument exactly.

`0600a19c` consumes R4–R7 and a fifth argument on the incoming stack. It pushes32 bytes (R8–R14 plusPR), reserves68 more at a1ae, computes newSP+0x66 at a1be, and reads a word there at a1d4. That is incomingSP+2, the low16 bits of the big-endian32-bit fifth stack argument. The original VIEW caller pushes32-bit16 at88be. A leaf tail wrapper that only uses caller-saved R0–R3 and restores/preserves incomingSP andPR forwards all five arguments without constructing a new stack frame. If written as C, declare and forward all five arguments and inspect the real SH2 output.

Additional exact guards:

| Address / bytes | Original hex | Meaning |
|---|---|---|
| `060051cc` / 4 | `06005270` | Tecmo task0 entry literal5270 |
| `0600515c` / 10 | `d51b4f266df6432b6ef6` | Load that task entry and tail-call scheduler creation |
| `0603c7e0` / 28 | `2fe62fd62fc62fb62fa62f962f864f22d30b7ffc430b6c43d80a60cc` | Mode argument preservation and low-byte conversion |
| `0600a19c` / 22 | `2fe660432fd62fc62fb62fa62f962f864f227fbcde51` | Native transition saves32 bytes then reserves68 |
| `0600a1b6` / 32 | `61f36053742481f271666063634381f466e32f711f3385fe600d6261622d6d11` | Fifth parameter read via incomingSP+2 |
