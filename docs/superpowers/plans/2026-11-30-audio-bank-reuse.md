# Reutilización verificada del banco de selección

> **For agentic workers:** Use superpowers:executing-plans to implement the checked steps. Root owns compilation and emulator execution; analysis agents are read-only.

**Goal:** Reduce the black interval from team selection to VIEW by avoiding a duplicate read of the already resident SE_06 sample bank.

**Architecture:** Keep the original sound reinitialization and sequence read. After ordinary ISO lookup and destination bounds checks, a small runtime helper accepts only the audited request and verifies every sample-prefix byte with FNV. A hit repairs the two original padding bytes and passes through the reader's existing complete-file verification; a miss performs the existing CD read without modifying memory.

**Tech Stack:** Freestanding SH2 C, original ST-V program, Python build guards, host C tests, Mednafen PCM and read-only native-frame observations.

**Spec:** User request of 2026-11-30 to reduce black loading screens; `native_cd_r03/original_boot/console/AUDIO_REUSE.md` and `console/contracts/audio_reuse.json` provide the preimage, ownership and fallback contract. Demo sound is a separate investigation; this change must not alter its timing or content.

## Global Constraints

- Initial LOADING only, before the first Tecmo logo; no native loading renderer.
- Resident kernel ends at or below `06003d00`; runtime stays within `002f6648..002f7000`.
- No new sample buffer, persistent audio state or cartridge RAM dependency.
- Only `SE_06.BIN`, kind 1, caller `06009994`, destination `25a0b000`, size 418364.
- Prefix 418362 bytes must hash to `49bf93fb`; restore only trailing halfword `ff37`.
- Common complete-file FNV must equal `78ab7ea1`; sequence load still restores its own overlapping `0008`.
- Keep real CD counters, errors, RTC handling, pause, P2 and reset controls.
- Freeze each disc, kernel, runtime and source snapshot before building another profile.
- Deliver each profile as `TecmoWorldCup98.bin` and `TecmoWorldCup98.cue`.

## Review Focus

- A correct header with a modified sample must fall back without any write: real-byte corruption tests.
- A nonmatching call or capacity must never access SCSP: wrong-request tests and the existing capacity guard.
- An audio cache hit must not retain borrowed kit memory: verify the existing kit lookup still invalidates on every non-kit request.
- The restored padding must not corrupt the immediately following sequence: canaries and a subsequent native SEQ load.
- Moving a hash routine must not call uninitialized runtime code: inspect boot copy order and a fresh cold boot, if relocation is needed for size.

---

### Task 1: Integrate the guarded reuse path

**Files:** Add `console/audio_reuse.c` and `console/audio_reuse.h`; modify `kernel.c`, `console/kernel_console.ld`, `build_original.py`, `prepare_payload.py`, `console/tests/test_audio_reuse.c`, `tests/test_audio_reuse.py`, and the audio audit documentation/contract.

**Interfaces:** `unsigned twc_audio_reuse(volatile TwcFsRecord *record)` returns zero on a miss or the required full-file FNV on a hit. It may change only the two padding bytes and `record->lba` (to zero) on a hit. The caller has already checked the real file size and destination capacity. New explicit `--console-audio-reuse` requires `--console-kit-cache`.

- [x] Run the real-byte host cases against the production helper: the valid resident bank must return `78ab7ea1`, restore the exact source bytes, and preserve canaries. Observe the missing behavior before implementation.
- [x] Implement the guarded helper and connect it to the existing local-hit path after file lookup and bounds checks. Build-time auditing must reject changed audio sources or original reset preimages.
- [x] Run `python3 -m unittest discover -s native_cd_r03/original_boot/tests -p 'test_audio_reuse.py' -v`; all real-byte hit, corruption, exact-request and zero-write fallback cases must pass.
- [x] Compile the complete SH2 profile and verify linked bounds. If needed, place `.text.fnv` in the runtime after proving every boot use occurs after the runtime copy.
- [x] Freeze the candidate and record source/BIN identity. Do not call a static freeze an emulator pass.

### Task 2: Measure and deliver

**Files:** Add the measured review under `docs`; update `docs/ESTADO.md`, `docs/RECUPERAR.md`, and `source_manifest.json`. Keep binary captures and disc packages outside Git.

**Interfaces:** Compare exact frozen v9.2 CD/MODE against a fresh candidate. The native SE_06 request must have zero physical CD bytes on a hit, the original complete-file FNV, and the unchanged sequence read. Read timing comes from native frames, not host duration.

- [ ] Compare selection-to-VIEW inputs, ready-task boundaries, read counters and audio. Record different opponent/resource paths if present instead of claiming a misleading total.
- [ ] Check cold boot, selection, VIEW, match, grass, pause/resume and title reset. Run a second profile frozen for SAROO.
- [ ] Run `python3 tools/check_sources.py`, then the exact disc and run-chain verification for both profiles.
- [ ] Obtain an independent code/evidence review, publish source and preserve the verified packages.

## Execution record

- Baseline: source commit `9a8dff70b715078eaa53ea00bcfd41a218bba742`, immutable V/W v9.2 builds.
- Decision: execute in the existing isolated feature checkout; no second full checkout is needed while only root writes and disk space is limited.
- Decision: user already authorized implementation and delivery, so proceed without a plan approval pause.
- Task1 evidence before the temporary-directory reset: five real-byte host groups and all43project contract groups passed. X compiled and passed cold title/menu/selection/VIEW identity checks. Its repeated bank request eliminated205sectors; the observed whole transition fell635→581frames, with a different three-sector rival background. Raw captures in/tmp were lost on the environment restart; analysis reports remain, and final comparisons will be repeated.
- Decision: retain both full checksums and accelerate their aligned RAM reads. A1044-case test first rejected the byte-only implementation, then passed aligned32-bit reads, exact FNV, odd starts/tails, zero length and bounds. Only the explicit audio-reuse profile enables this kernel optimization. The SH2 compile and independent review passed; timing still needs a new frozen image.

### Added task: preserve music through the extended demo

**Cause:** The original song ends normally after about59.3seconds of PCM; the CD demo, extended by readable cards and synchronous loads, continues for about122.6seconds more. The SCSP command history contains the original start and no later stop. Restoring the old card waits alone would not cover the load time.

**Files:** `console/seq_loop.py`, `tests/test_seq_loop.py`, `console/demo_stop.s`, `tests/test_demo_exit.py`, and the existing prepare/build/pack pipeline.

**Interfaces:** `transform_demo_seq(original)` returns a derived bank and a source/semantics report; `program_patches(epr)` returns the exact two native extent patches. New `--console-demo-loop` is explicit and requires console mode. Catalog inputs remain unchanged.

- [x] Test the original score's3389events and their timing across two complete periods; insert native loop markers and rebase199references, preserving song0, the tempo values and the10072-byte physical bank. The tempo-loop pointer is explicitly changed after the runtime defect described below.
- [x] Preserve the last192ticks of sustained notes; each loop is6840ticks. Extend the original native length/map10070→10072 so the final marker is inside both extents.
- [x] Integrate the derived raw SEQ into preparation and packing with independent exact-source checks; require the original SG_DRV SHA.
- [x] Stop music at the natural demo exit: replace only the original BSRcleanup at06006b3e with a guarded near veneer. Preserve the original epilogue, SP and return PR before tail-calling cleanup. Move the52-byte backup-reset helper from the statistics cave to the already installed runtime to make room.
- [ ] Run a full audio demo and prove continued PCM beyond the old cutoff, natural completion and silence at the subsequent title. Also verify Start exits stop the loop.
- [ ] Repeat loading, video and control checks against final frozen CD/MODE and SAROO images. Publish only tested images, with emulator/hardware limits stated.

**Ruling:** Use the original sound driver's loop opcodes rather than restarting music from the SH2 scheduler. CD reads can block that scheduler for seconds; the native sound CPU can loop without that delay. This repeats the existing tune and preserves readable cards; it is an intentional adaptation to CD pacing, not a claim of exact original arcade audiovisual timing.

### Runtime correction before release

Y/Z are rejected internal candidates, not final images. The full Y PCM capture exposed a defect missed by the original static event/tick checks: its first pass matched the reference timing but the second was about20.4% slower. The native tempo loop at song header+6 returned to a zero-duration initialization entry. The driver's unsigned SUB.L/BCC countdown then remained underflowed, retaining tempo500000 and Q8advance49 rather than410958/59. The observed MCA had countdown0xffd29095.

The derived SEQ now changes only that header field from0008 to0010, looping directly to the original positive-duration6840-tick tempo entry. All musical events and tempo values remain intact. Eleven targeted tests include an independently decoded native unsigned-counter model, exact SG_DRV preimages, three repeat periods, controller/program/pitch values before every note, and rejection of the old loop. Three tests first failed, then all eleven passed.

Final freezes: AA CD/MODE BIN735c79bae290c796643b24eb3bd6a829497ed00b4fbb767babfe8c35c90a2f37; AB SAROO BINb3e70393291b5bca14dc1e2fddc0526d1326a1f0ef306a2afcc935682c622ad6. Each contains181 inventoried files; derived SEQ SHA05377dd70972ba04f1ccf1147b859b83bb300a8a3118d43f3dd8e0ae8105c84d. Each passes31 independent linked/disc checks, and the same checker rejects old Z on its tempo-loop destination. Full final runtime acceptance remains required.

The review's two minor source issues were also corrected before these freezes: unknown compiler byte order now fails explicitly, and the test comment no longer describes FNV32 as collision-free. The1044 host byte/alignment cases and an undefined-byte-order negative compilation pass.
