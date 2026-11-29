# Tecmo World Cup 98: MODE/CD first executable checkpoint

User decision, 2026-11-29: MODE/CD is the target. SAROO-specific residency and MCU firmware are outside this path.

## Goal of this checkpoint

Build a Saturn CD diagnostic which reads verified original SH-2 helper code from the disc, executes it under a controlled calling context, checks its observable memory effects, and returns to the loader cleanly. In parallel, derive the original cartridge resource catalog and the contract a CD-backed replacement reader must satisfy.

This checkpoint is an implementation step toward the game conversion. It is not a title screen or a playable match. The UI and delivery filenames must say that explicitly.

## Available and missing input

- Original EPR program is verified against the pinned R00 SHA-1 and CRC32.
- Three complete 4 MiB data chips are verified.
- The fourth data chip `mpr20824.15` is still truncated in the latest attached `twcup98.zip`, with the same source SHA-256 as R00.
- `stvbios.zip` is intact. `segabill.zip` supplies the arcade billboard device firmware, not the missing Tecmo data chip.
- Source archives remain unchanged.

## Implementation choices

- Reuse the supplied Jo Engine compiler, CD filesystem, display, input and cache helpers for the diagnostic.
- Use standard Saturn work RAM for this bounded diagnostic. The full game's RAM expansion requirement remains unmeasured.
- Load only complete, hash-verified snippets, including every PC-relative literal and internal branch target they require.
- Prefer relocatable code buffers if disassembly proves the snippets self-contained. Otherwise reserve and verify exact addresses before writing any code there.
- Protect the diagnostic's register context, stack and memory; restore GBR, SR and callee-saved registers after original code returns.
- Mask interrupts only during the bounded original calls if changing GBR could affect the loader interrupt handlers; never call CD routines with those altered registers.
- Check the helper's expected matrix/flag effects and guard regions. A helper image with wrong length/fingerprint is not executed.
- Preserve original opcodes. Native execution does not use a SH-2 interpreter.
- Present observed results and deterministic failures on screen. Do not label a compiler success as execution success.

## Evidence and acceptance

1. Source EPR and extracted snippets match their expected identities.
2. Host tests catch changed/truncated snippet input and incorrect expected helper results.
3. The SH-2 executable compiles/links without project warnings; the link map confirms memory boundaries.
4. The CD filesystem contains the named payloads, entry binary and Saturn IP metadata; raw BIN sectors and CUE references validate.
5. Emulator execution is attempted. A rendered screen, video frame, or independently decoded emulator state must substantiate any claim that original instructions returned successfully.
6. Real Saturn/MODE execution remains unverified until a hardware test. No performance/fidelity claims for the full game follow from this probe.

## Next game work

The resource catalog, native read ABI, protection sequence and CD transfer design continue the actual port. Full asset coverage and end-to-end gameplay remain blocked by the incomplete last data chip and unimplemented original startup/services.
