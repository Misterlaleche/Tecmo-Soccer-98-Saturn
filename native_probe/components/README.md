# Original SH-2 helper diagnostic

This component executes two bounded routines from the user's verified `epr20819.24` on the Saturn's master SH-2. It is a diagnostic milestone, not a game startup, title screen, or match. The source contains a new wrapper and verifier; the original code remains in separately packaged private input files.

## Integration

Compile `twc_probe.c`, `twc_probe_checks.c`, and `twc_probe_call.s` with the project's Jo Engine SH-2 toolchain. Include `twc_probe.h` from the CD loader and call:

```c
int code = twc_probe_run(matrix, matrix_bytes, flag, flag_bytes, &report);
```

Load `MATINIT.BIN` and `FLAGSET.BIN` with `jo_fs_read_file()`. Pass the actual file lengths, excluding the loader's trailing NUL. The input allocations stay owned by the caller and can be freed after the call. Call synchronously from the master CPU after `jo_core_init()`; the component is not reentrant.

A complete pass has `code == TWC_PROBE_PASS`, `report.passed_checks == TWC_CHECK_ALL` (`0x1f`), and `report.calls_completed == 5`. The report keeps the actual matrix, all four flag inputs/outputs, return values, and before/after GBR, SP, and SR for each call.

The component uses `jo_memcpy()`, `jo_memset()`, and the SDK's `jo_cpu_cache_purge()`. It does not provide a CD loader, entry point, linker script, or disc packaging rules.

## Input identity and exact slices

The source EPR is 1,048,576 bytes with SHA-1 `f66cc955181720661a0334fe67fa5750ddf9758b` and CRC-32 `d930dfc8`. Offsets below are into the raw EPR file, with its original byte order. The full 156-byte matrix region is required, including its writable matrix area.

| Private CD file | Raw EPR half-open range | Length | SHA-256 | Runtime FNV-1a-32 |
|---|---|---:|---|---|
| `MATINIT.BIN` | `[0x5a670, 0x5a70c)` | 156 | `00f33f08523a487a4ef4b03d4e84500452c18d23ba6824e8ffe82fb8da55617a` | `23e7bfa6` |
| `FLAGSET.BIN` | `[0x5ac54, 0x5ac6e)` | 26 | `e321c0d89319c62d7580b3a535a592183761f374af54ca8b769246e385169cf7` | `afc344a6` |

Host packaging validates the full EPR and each slice with strong hashes. The small runtime fingerprint detects accidental file mix-ups or corruption; it is not a cryptographic authenticity mechanism.

## Matrix helper: original entry `0x0605a670`

The invoked entry takes no C arguments. It uses GBR as its scratch-state base and computes a matrix pointer relative to its own code. The traced path is:

1. Clear byte `[GBR + 0x20]`.
2. Compute the matrix pointer with the `MOVA` at entry offset `+0x04`.
3. Branch from `+0x06` to `+0x26`, storing the matrix pointer into longword `[GBR + 0x1c]` in the branch delay slot.
4. Write twelve 32-bit words at matrix offsets `0x00..0x2c`, with `0x00010000` at word indices 0, 5, and 10, and zero everywhere else.
5. Return at `+0x44`, setting `R0 = 1` in the return delay slot at `+0x46`.

The resulting 3-by-4 matrix is the identity in 16.16 fixed-point form. Only R0, R1, and R2 are clobbered. This path has no subroutine call, stack access, absolute memory operand, hardware access, or external literal dependency.

For a relocated base `B` aligned to four bytes, `MOVA` uses `((B + 4 + 4) & ~3) + 0x19 * 4`, which equals `B + 0x6c`. The internal branch remains at `B + 0x26`. The 48-byte writable matrix therefore occupies `[B + 0x6c, B + 0x9c)`, entirely inside the 156-byte input copy. No opcode or literal patch is needed.

The skipped bytes at offsets `+0x0a..+0x24` and `+0x48..+0x6b` contain neighboring code, but the selected entry never executes them. The verifier requires those bytes to remain unchanged after the call.

## Flag helper: original entry `0x0605ac54`

The helper reads the 16-bit word at `[GBR + 0xc0]`, ORs bit `0x8000`, writes the result back in the return delay slot, and returns its sign-extended value in R0. Only R0 and R1 are clobbered. Its executed path is five instructions at offsets `+0x00..+0x08`.

The PC-relative word load at `+0x02` reads the original `0x8000` literal at `+0x18`: `B + 2 + 4 + 9 * 2 = B + 0x18`. The full 26-byte slice is therefore copied. Four-byte alignment satisfies both helpers. No absolute-address patch is needed.

| Input word | Output word | Returned R0 |
|---|---|---|
| `0000` | `8000` | `ffff8000` |
| `1234` | `9234` | `ffff9234` |
| `8001` | `8001` | `ffff8001` |
| `ffff` | `ffff` | `ffffffff` |

The adjacent entry at original address `0x0605ac5e` clears the flag **and writes a VDP2 register**. It is not invoked. Resetting the fixture between tests is a C write to the private scratch block, not a call to that adjacent routine. The skipped bytes are copied only because the setter's required literal follows them, and their integrity is checked after every invocation.

## Wrapper and memory contract

The GNU SH-2 C ABI supplies the wrapper with entry in R4, scratch GBR in R5, and trace pointer in R6. The assembly preserves PR, SR, GBR, and the trace pointer on the existing stack, raises the SR interrupt mask to `0xf`, selects the private GBR, and calls the verified entry. It then restores GBR before restoring SR, restores PR and the original SP, records the after-values, and returns the helper's R0. R8–R14 are untouched. The wrapper has no relocations and is not a general-purpose caller for unreviewed game functions.

The linker owns a 536-byte, four-byte-aligned BSS workspace. It contains separate code copies, a 256-byte scratch block, and six 16-byte guards. The matrix and flag copies begin at workspace offsets 16 and 204; scratch begins at 264. The flag copy has two additional guarded padding bytes. No expansion cartridge is required.

Do not copy the helpers to their original absolute addresses in a standard Jo build. Those addresses can overlap Jo's BSS/heap backing storage. Compiler-assigned BSS avoids that collision and keeps this workspace distinct from the SDK's allocator. Check the final link map for the complete program's RAM usage.

After copying code, the component calls the SDK's cache purge before the first invocation. Neither selected helper accesses the ST-V cartridge, ST-V BIOS, protection registers, controller I/O, VDP, or sound hardware. Maskable interrupts are disabled only around the bounded native calls. The ordinary engine context is restored before each call returns.

## Verification and failure reporting

The runtime checks exact input sizes and fingerprints before execution. It then checks the expected return values, all matrix words, every scratch byte, preserved code bytes, all guards, and exact GBR/SP/SR restoration.

`failure_offset` uses these domains:

| Domain | Meaning |
|---|---|
| `0x00000 + offset` | Byte or word offset in the selected code/matrix copy |
| `0x10000 + offset` | Byte offset within scratch |
| `0x20000 + 16 * region + byte` | Guard region; order is matrix before/after, flag before/after, scratch before/after |
| `0x20060`, `0x20061` | Extra flag padding bytes |
| `0x30000`, `0x30004`, `0x30008` | GBR, SP, or SR mismatch |

`failed_case` is `UINT32_MAX` for an input or matrix failure, or the flag case index 0–3. On success it returns to `UINT32_MAX`. Input/return errors populate `expected` and `actual`; the code enum in the public header identifies which comparison failed.

The host checker tests are independent of the SH-2 execution path. They verify the acceptance/rejection logic for identity-matrix errors, incorrect GBR pointers, collateral scratch writes, code corruption, flag-bit errors, guard overruns, unbalanced SP, and unrestored GBR/SR:

```sh
cc -std=c99 -Wall -Wextra -Werror -I. tests/test_checks.c twc_probe_checks.c -o /tmp/twc98-check-tests
/tmp/twc98-check-tests
```

Run from this component directory. The observed result was **18 checks, 0 failures**. Both C files compile with the SDK target headers and Jo flags; the assembly object is ELF32 big endian SH-2 with no relocations. These checks establish buildability and verifier behavior. They do not establish execution on a Saturn or in a Saturn emulator; those require the complete disc and separate runtime evidence.

## Provenance

The original entry addresses also appear in the PC reference project's [AOT seed manifest](https://github.com/mapacheopi-blip/tecmo-world-cup-recomp-98/blob/317383cfd3efc4e1f094748629948fe392bafbf8/native-port/aot-entries.json), pinned at commit `317383cfd3efc4e1f094748629948fe392bafbf8`. That manifest identifies static-discovery seeds, not completed native Saturn support. The helper contracts and relocation bounds above were checked against the user's hash-verified EPR bytes. No generated PC game translation, upstream captured firmware, or original game bytes are embedded in these component sources.
