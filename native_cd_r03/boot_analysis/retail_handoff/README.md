# Retail-compatible replacement for ST-V startup service 628

`twc_retail_handoff_reset()` is a freestanding SH2 C-ABI implementation of the platform handoff needed by this game's first startup service. It is ready for the original-boot project's wrapper to call. The wrapper must record a nonzero result and trap; it must not return to the game on a failed reset. It has compiled successfully but has not itself been exercised by the successful earlier boundary probe, which deliberately stopped before this service.

## Source contract and installation proof

The audited source is the supplied **USA ST-V BIOS `epr-17952a.ic8`**, byte-swapped within each 16-bit word for the CPU view. Its SHA256 as supplied is `bac5a52794cf424271f073df228e0b0eb042dede6a3b829eb49abf155e7e0137`. Early BIOS code at CPU ROM `0x29a..0x2b0` installs the service pointers using a BE16 offset table at ROM `0x530` and BE32 target table at `0x564`, relative to RAM `0x06000200`. The entry at ROM `0x550` is `0x0428`; its target at ROM `0x5a4` is `0x000034c4`. Thus the initial `SEGA` placeholder at ROM `0xc28` is not the runtime value of service slot `0x06000628`.

The supplied Japan BIOS `epr-20091.ic8`, raw SHA256 `ac778ec04aaa4df296d30743536da3de31281f8ae5c94d7be433dcc84e25d85b`, is a separate comparison input. Eight recorded ranges covering slot installation, the reset wrapper/helper, SCU reset, SH2 defaults and sound/cache helpers are byte-identical between these two BIOS versions. See `contract_verification.json` for exact ranges and their hashes. This is a bounded comparison, not an assertion that the complete BIOS images match. Word `0x3068` differs (`0x4000` in USA, `0x1000` in Japan); it lies outside the executed SH2-defaults function and its referenced literal pool. The source annotations and disassembly below remain explicitly attributed to the USA image.

The function at ROM `0x34c4` calls `0x34e6`, then, if display is enabled, waits for VBlank and writes `TVMD & 1` to disable display. Its helper clears bit `0x40` in state `0x06000824`, stops the slave and sound CPU, resets DMA/SCU and SH2 interrupt defaults, changes cache state, resets master/slave vector pages and unmasks CPU interrupts. The helper also registers the resident ST-V VBlank callback through slot `0x618`; that resident callback is a larger platform dependency.

The C shim implements hardware and retail-vector postconditions needed before original SGL initialization. It is not a byte-for-byte copy of BIOS code and does not supply the ST-V scheduler, credit system or input-state publisher.

## Retail vector and service proof

The supported retail BIOS is the supplied `mpr-17933`, SHA256 `96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f`. Its cold-copy descriptors are:

| Retail ROM descriptor | Longwords | Destination | Runtime source |
|---|---:|---|---|
| `0x338` | `0x84` | `0x06000000` | `0x20000600` |
| `0x344` | `0x238` | `0x06000220` | `0x20000820` |

The handoff copies only 128 longwords for each vector page: ROM `0x20000600` to RAM `0x26000000`, and ROM `0x20000a00` to RAM `0x26000400`. It leaves the retail resident code and API pointers intact. It removes old Jo vectors that would otherwise target overwritten high-RAM code.

Retail slot `0x06000300` points to `0x06000794` (source ROM `0xd94`). That implementation substitutes the resident RTS handler `0x0600083c` for a null R5 and stores the result in `0x06000900 + vector×4`. Calling it for vectors `0x40..0x5f` resets all 32 SCU callback slots at `0x06000a00..0x06000a80`. This is necessary in addition to resetting the master vector page. ROM `0x1000..0x1080` is filler, so it must not be copied as a callback table.

Retail slot `0x06000280` points to `0x06000810` (source ROM `0xe10`) and copies exactly 128 bytes from R4 into priority table `0x06000a80`. The shim passes the retail default table at ROM `0x20001080`. Retail slot `0x06000340` points to `0x060007b0` and writes the interrupt-mask shadow and corresponding SCU mask/status registers.

## Explicit adaptations and limits

- The relocated ST-V state base defaults to `0x06003d00`, mapping original `0x06000600..0x06000900` with bias `0x3700`. Only the source-proven status-bit writes at original `0x65b` and `0x824` occur. No service pointer in the window is replaced by this shim.
- The shim retains kernel `[0x06000d00,0x06003d00)` and private window `[0x06003d00,0x06004000)`. It uses the caller's existing stack, preserves callee-saved registers and returns with balanced SP. It sets VBR to `0x06000000`, GBR to `0xfffffe00` and SR to zero on success. The original game's next trampoline establishes its own stack, GBR and cache state.
- Source BIOS ROM `0x40c0` asserts sound reset through SMPC PDR2 bit 4. This is arcade wiring. [Pinned MAME `stv.cpp`](https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/mame/sega/stv.cpp), function `pdr2_output_w`, directly maps that bit to the 68K reset line. The Saturn replacement uses SMPC command 7, SNDOFF, and validates completion instead of changing a controller-port output.
- The loader must already have stopped the slave, disabled and drained DMA, stopped VDP1 drawing and settled manual framebuffer changes. The shim does not restart any of that work.
- It restores retail default VBlank handling instead of the unavailable ST-V resident callback from slot `0x618`. Consequently, it establishes a safe interrupt platform for original SGL initialization, but it does not yet reproduce the ST-V per-frame state publisher. The subsequent engine must install its own handlers and the port must provide the remaining state services.
- The ST-V helper's write to A-bus address `0x257ffffc` is not emitted. It is outside the Saturn SCU/register ranges used by this CD port; no corresponding cartridge-side service is assumed. The actual SCU A-bus timing register writes are retained.
- Cache purge uses CCR purge/disable followed by final enable, in place of the BIOS's manual four-way tag-clear loop. There is no copied BIOS binary in the implementation or the generated CD payload.

Return codes are `0x62801` for a retail ROM/API fingerprint mismatch, `0x62802` for failed sound-off completion, and `0x62803` for a VBlank wait timeout. All failures leave CPU interrupts masked. The full BIOS identity belongs to the build/run harness; the runtime fingerprints protect the exact table/API assumptions.

## Compile

```sh
/workspace/scratch/9ccfcf27ee46/cd_environment/sdk/joengine-2026.7/Compiler/LINUX/bin/sh-none-elf-gcc-8.2.0 -m2 -mb -Os -ffreestanding -fno-builtin -fomit-frame-pointer -Wall -Wextra -c twc_retail_handoff.c -o twc_retail_handoff.o
```

The verified object is ELF32, big-endian SH2, with no undefined external symbols. It contains 740 bytes of `.text` including the bounded SMPC waiter. The generated assembly shows only R8/R9 need saving; they and PR are restored on every exit, while R10–R14 are untouched. The final success path sets GBR/SR, returns zero and restores the saved registers without another flag-changing instruction. Integrate the source into the resident kernel rather than treating this object as an absolute-position binary.

Run `PYTHONDONTWRITEBYTECODE=1 python audit_contract.py` to reproduce the 15 static source/provenance and vector-layout checks. These checks do not execute the SH2 shim.
