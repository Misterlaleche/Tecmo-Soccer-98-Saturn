# v8 console gateway and UI implementation

## Scope and ownership

Implemented in `/tmp/tecmo-title-select-worktree`:

- `native_cd_r03/original_boot/console/console_gateway.c`
- `native_cd_r03/original_boot/console/console_ui.c`
- `native_cd_r03/original_boot/console/tests/test_gateway.c`
- `native_cd_r03/original_boot/console/tests/test_ui.c`
- `native_cd_r03/original_boot/tests/test_console_gateway.py`
- `native_cd_r03/original_boot/tests/test_console_ui.py`

The shared ABI, loader, linker, patches, CRT publisher, settings codec, backup storage, and final integration are owned by the other agents. No emulator was started by this agent. Earlier disassembly and cave audits are in `FLOW_AUDIT.md`, `flow_contract.json`, and `poll_region_refs.json` in this directory.

## Resident gateway

Opening START only requests the console menu. The original game-start service and `selected_players` publication occur only after the overlay returns a valid New Game player mask and both requested services, if applicable, explicitly succeed. Menus accept player 1, player 2, or both. START in Tecmo/attract first follows the original scene cleanup, then the resident dispatcher re-enters the title and automatically opens its menu. The dispatcher remains in HWRAM throughout the original game controller because the game reuses the overlay's LWRAM.

Stable counters:

- `menu_opens`: overlay menu entered.
- `new_games`: valid New Game mask fully accepted by the original start services.
- `scene_returns`: original game controller returned.
- `last_action`: 1 boot restore; 2 attract START request; 3 menu opened; 4 menu cancelled; 5 New Game accepted; 6 game returned. Neutral polls do not overwrite it.

Fault codes: `c8010001` bad state/ABI; `c8010002` invalid overlay return; `c8010003` unexpected start-service response; `c8010004` unexpected boot-overlay return. Root owns durable failure reporting and halt behavior.

## Transient UI

Mode 0 restores preferences or explicit defaults into both the resident state and the original private configuration window. It records `load_status` and performs no drawing, yielding, or early call to `0600506a`.

Mode 1 provides New Game/Options, original-font rendering, and real scheduler yields. Opening A/START/B is released before another action is accepted. D-pad repetition begins after 18 ticks and repeats every 5 ticks. Main-menu B returns to the title prompt. The UI returns a player mask for New Game; it never writes `selected_players` or calls the original start service.

Options edit a local draft. Difficulty, Play Time, Extra Time / V-Goal, and Penalty Shootout use the original valid configuration values. Non-exposed configuration bytes are preserved unless Default is selected. Default modifies the draft only. Save & Exit records the storage result, increments `save_writes` only on success, publishes preferences, and only then calls `0600506a`. Failure remains visible in Options and does not apply the configuration.

CRT Adjust draws its reference frame and center using normal font coordinates. It previews only resident `x/y` in the range -16 through +16; it does not write hardware display registers or call a resident CRT function. A/START accepts the adjustment into the Options draft. B restores the values at CRT entry; B from Options restores all previously applied values. Root's VBlank publisher applies and restores the display transformation and background gating.

## Verification

The gateway's 12 host scenarios first failed against the empty production skeleton, then passed against the implementation. The UI's 11 host scenarios likewise failed first and then passed. UI tests link the real settings codec and replace only hardware/storage boundaries. They cover boot restore/default/error, held opening START, player 2, cancel without apply, durable save before apply, visible save failure, Default cancellation, nested CRT cancellation, and clamped adjustment followed by save.

Commands:

```
python3 -m unittest discover -s native_cd_r03/original_boot/tests -p test_console_gateway.py -v
python3 -m unittest discover -s native_cd_r03/original_boot/tests -p test_console_ui.py -v
```

Both production files compile with the project's SH-2 compiler using `-m2 -mb -Os`, freestanding, section splitting, and warnings enabled. Neither object has mutable static data or BSS. Gateway text totals 648 bytes: boot 84, poll 408, dispatch 156. The auxiliary original-poll region can hold boot plus dispatch (240 bytes) only after the three externally referenced literal words are relocated as documented in `poll_region_refs.json`.

The first full overlay link exposed a compiler helper caused by a variable shift in the UI's hexadecimal error formatter. This was corrected to constant `value >> 28` and `value <<= 4` operations. All 11 UI scenarios passed again. The corrected SH-2 object has only four unresolved symbols: `twc_console_defaults`, `twc_console_storage_load`, `twc_console_preferences_valid`, and `twc_console_storage_save`. It has no libgcc, CRT, libc, or BSS dependency. UI text totals 2,330 bytes before linked read-only data and alignment.

Compiler-reported own stack frames: gateway boot 12 bytes, poll 20, dispatcher 8; UI overlay 112, draw-options 56, draw-CRT 20, input poll 20, action-release 16, menu draw 16, offset formatting 8, clear 4. These are per-function frames, not a bound on the full nested call chain. The title task has a 1 KiB original stack; root must include its original callers, loader, storage driver, and native print/scheduler calls in the final stack assessment.

## Remaining integration evidence

The host tests establish state transitions and publication ordering, and SH-2 compilation establishes ABI/code-generation compatibility. They do not establish Saturn runtime behavior, display quality, backup BIOS behavior, full stack headroom, optical-load timing, or real-controller responsiveness. Root owns the full overlay link, binary prior-byte guards, runtime captures, cold-save restore check, and final hardware-user deliverable.
