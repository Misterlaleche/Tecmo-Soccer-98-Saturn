# MODE/CD native helper checkpoint implementation plan

**Goal:** Execute bounded, verified original SH-2 routines loaded from a Saturn disc and establish the CD resource-loading contract.

**Architecture:** Jo Engine supplies a small diagnostic loader; original helper bytes are CD payloads verified before execution. Isolated SH-2 wrappers establish and restore register context. Host tooling audits source data and prepares those payloads. Resource catalog work is independent of the executable diagnostic.

**Tech stack:** Python 3, C99, SH-2 assembly, supplied GCC 8.2.0 and Jo Engine, ISO9660/raw MODE1 BIN/CUE, Mednafen 1.32.1.

**Spec:** `docs/design.md`.

## Constraints and review focus

- Target MODE/CD; no SAROO requirement or firmware changes.
- Never treat the incomplete fifth chip as complete or replace absent bytes with filler.
- Check code payload lengths, fingerprints, alignment, instruction dependencies and memory bounds before calling them.
- Restore machine context after original routines; changing GBR cannot corrupt loader interrupts.
- Distinguish tools passing, emulator execution and real hardware validation.

## Tasks

- [x] Verify direct attachments and record unchanged truncated game archive.
- [x] Derive native helper contracts, expected outputs, wrappers and guarded verifier.
- [x] Prepare verified payloads from the intact original EPR; exercise malformed-input rejection.
- [x] Integrate CD reads, result screen and repeatable diagnostic state in the loader.
- [x] Compile and create ISO/BIN/CUE; independent image/layout audit accompanies delivery.
- [x] Execute in Mednafen and capture observed results; screen and independently parsed RAM agree.
- [x] Produce a catalog/ABI report for the game's CD backend from available verified chips.
- [x] Review source and evidence; a separate one-byte-corrupted CD payload is rejected with zero original calls.
- [x] Prepare R01 package with explicit scope, reproduction instructions and remaining blocker; persistence is recorded by the delivery receipt.

## Ownership

Root owns diagnostic main/build integration, plan, packaging and final verification. The helper component agent owns `components/`. The environment agent owns `cd_environment/`. The cartridge analysis agent owns `cd_analysis/`. These paths are distinct; integration follows returned interfaces.
