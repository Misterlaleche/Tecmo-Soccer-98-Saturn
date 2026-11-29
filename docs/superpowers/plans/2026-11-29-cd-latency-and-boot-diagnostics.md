# CD latency and boot diagnostics implementation plan

> **For agentic workers:** Use superpowers:executing-plans for the native backend and delegate independent inspection/diagnostics. The user has already authorized continuing the port and preserving GitHub; this bug repair does not require another approval.

**Goal:** Correct excessive synchronous CD delays and make the still-unlocalized physical Saturn startup failure observable.

**Architecture:** Retain the original cooperative game and native input paths. Replace per-command video waits with bounded CD-sector event waits and a short interrupt-protected command/response transaction. Cache only validated root-directory metadata, using the existing 2 KiB scratch buffer. Display boot stages and early reset errors through the retained launcher text map.

**Tech stack:** SH-2 C/assembly, Jo Engine 2026.7, Python host verification, Mednafen 1.32.1.

**Spec:** The user's report of very slow Tecmo/title/demo transitions, ordinary controls apparently unresponsive while credit works, and a physical Saturn remaining on the launcher. Baseline v5 is BIN `c4127690f727b2f5c946ec4e04c3c1eb669c5a04d96d1237f306542ebf31560f`.

## Constraints and review focus

- Keep resident `[0x06000d00,0x06003d00)` and private `[0x06003d00,0x06004000)` boundaries; no new cartridge RAM dependency.
- Preserve ROM and payload checks, bounded timeouts, explicit errors, and historical v5 evidence. Never resume a state with a changed disc/kernel.
- Clear sticky CSCT before querying sector count; a sector arriving during the response must remain observable. A CSCT event alone never proves the requested count is ready.
- Restore the exact SR on success and every command error; enable interrupts during sector/data/end waits. Do not turn the full CD read into an interrupt-disabled section.
- Cache invalidation, missing names, directory wrap, malformed metadata, and tail reads must retain bounded exact-byte behavior.
- A screenshot/host-counter equality is not control responsiveness. Observe `060764d8` main-loop progress and a held control reaching the game's snapshot.
- Boot display is valid only during the known launcher layout, especially before successful reset disables it. No claim of physical hardware success without a physical result.

## Tasks

- [x] Preserve v5 and quantify the failure: retained Right/A transition has 276 native frames, 192 CD commands, and 11 metadata batches of 15 total; a 112-frame subinterval advances zero game loops.
- [x] Isolate source at canonical main `eb5fb4a40e094208e6f62f021133078b9062691d`. Freeze experiment A with only sector-query video pacing and compare fresh boots.
- [x] Add a register-model test for event-driven reads, including sticky-event races, rejected commands, response timeout, missing sectors, and restored SR. Establish the failure against the paced implementation before changing the algorithm.
- [x] In `original_boot/backend/twc_cd_hw.c`, gate count queries on CSCT and protect only the CR transaction. Keep exact count checks, DRDY/FIFO/EHST order, and bounded waits.
- [x] In `twc_cd_reader.c`, cache validated root extent/length and last matching directory sector (12 B); reset on CD init. Test wrap/missing/corrupt/read-failure cases and verify fewer metadata reads for related files.
- [x] In `main.c` and a small shared display header, show direct boot stages and reset failure code; preserve the original halt checks. Verify normal cold boot and a separately identified forced-failure diagnostic.
- [x] Build and freeze each candidate; validate the linked map and all prepared resources. Run fresh Mednafen boot, timed selection, held direction/action, and a representative match segment with PCM/video as needed.
- [x] Review exact changes, update status/recovery/manifest and publish source/evidence. Deliver a clearly identified BIN/CUE candidate with measured improvements and the remaining physical-hardware question.

## Verification completed before publication

- Source/host gate: 18 groups passed; 1,214 manifest entries. The final manifest is refreshed after preserving this gate receipt.
- Frozen B input acceptance: 25 checks passed; independent reread produces identical report SHA `55229c1ffc815ed479ee440c57909d041424e0913cbedcc48784b454b7ce36dc`.
- Matched selection load: original-loop deficit 104 to 52; commands 102 to 51. This does not establish whole-game responsiveness.
- The temporary missing human flag was an original goal cinematic; later kickoff and active human input were verified without native changes.
- Source publication was read back from GitHub, and both verified archives were saved. The final delivery metadata and recovery checks are preserved in `docs/evidence/cd_latency_20261129/release_artifacts.json`. Physical Saturn startup still requires a user observation.
