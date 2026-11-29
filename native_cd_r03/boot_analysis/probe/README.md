# Original startup from Saturn CD: first-service probe

This disc loads a verified section of the original Tecmo World Cup ’98 program from CD, hands high work RAM to that program, and executes its original startup at `0x06004000`. It records and stops at the first ST-V BIOS service. This is a bounded original-code execution probe; it does not run the game main loop, load a title, or implement that BIOS service.

## Observed execution: run 02 passed

On 2026-11-29, the built CUE/BIN ran for 25 seconds in the supplied Mednafen environment, with a retail USA/Europe BIOS, no cartridge and sound disabled. The captured machine state passes **all 19 inspection gates**. The author of the probe reran the inspection independently against the saved state and confirmed the same result. The image was not changed during the run and is frozen at the hashes below.

The CPU stopped at `0x002f0502` in the terminal loop. The captured original call has PR=`0x06004032`, SR=`0xf1`, R4=`0`, R5=`0x05cc0000`, R6=`0` and SP=`0x002feffc`. Report phase is 6, error is 0, quiesce flags are `0x3f` and memory-validation bits are `0x0f`. Both clear-region counts are zero. Independent state inspection confirms zero BSS, zero VDP1 VRAM and zero CPU-visible framebuffer bank 1. FBCR is 3 with no pending change. Retained BIOS RAM hashes before and after are both `bc902dff`; the staged and executed program bytes exactly match the verified prepared payload.

| Frozen evidence | Bytes | SHA256 |
|---|---:|---|
| `game.cue` | 88 | `a963ecf449a707428122f1b2d06917b37334f1f523c2512b2da5b508b61424c8` |
| `game.bin`, actual CUE-referenced input | 997,248 | `65570be37d401871392a7f134c72eee42e0045c71820d40e33ffb6ae70521b4b` |
| `game.iso`, corresponding analysis image | 868,352 | `048d223a611cdc226120f1df3514c7ea7c741a6ff6bf7a6746c241d324dccf87` |
| Run 02 `.mca` | 582,018 | `34fb52589dfc6ddc22fec7d359fba30fc90a8c81c7552060f45a7ef04aee919e` |

The saved state is `evidence/run02/emulator_state/mcs/game.aed8572be4f9b4934224e7fcc052db2e.mca`. `evidence/run02/run.json` records the actual command and before/after image hashes; `verified_execution.json` and `independent_validation.json` record the inspection. Run 01 is preserved with its failed video-bank gate and diagnosis. This is emulator evidence of the startup slice; it does not establish operation on physical Saturn or progression beyond the first service.

## Build and inspect

From this directory, using the prepared Jo Engine 2026.7 toolchain and the verified, user-supplied EPROM:

```sh
PYTHONDONTWRITEBYTECODE=1 python build_probe.py
PYTHONDONTWRITEBYTECODE=1 python verify_build.py
```

`build_probe.py --sdk /absolute/path/to/joengine-2026.7 --epr /absolute/path/to/epr20819.24` overrides those inputs. It compiles the transition, validates the original EPROM, prepares the two CD files, and builds `game.cue` with its paired `game.bin`. Its engine-object copy under `build/sdk/jo_engine` isolates compilation from the other project. The full build log is `build/compile.log`. `--prepare-only` builds the transition and payload files without rebuilding the Jo disc.

The image uses the existing `cd_environment/bin/mkisofs` adapter and the SDK's Saturn header/build tools. No ST-V or Saturn BIOS image is included in this disc. `PROGRAM.BIN` contains original program bytes from the user's ROM and is a private build output.

After booting the disc, the takeover begins after 120 display frames. The visible loader screen remains on screen after the takeover; it is not a completion indicator. Capture a Mednafen state and inspect the actual report and RAM:

```sh
PYTHONDONTWRITEBYTECODE=1 python inspect_boot_state.py /absolute/path/to/capture.mca --output runtime_validation.json
```

The inspector reads the existing Mednafen state parser in `cd_environment/read_state_memory.py`. It independently compares the staged and executed payload, checks the complete cleared BSS, verifies the retained BIOS hash against captured memory, and checks captured registers and terminal PC. A nonzero exit status means that the expected boundary has not been demonstrated. `verify_build.py` checks construction and patch invariants only; a passing build check is not execution evidence.

## Exactly what is executed and changed

The original big-endian EPROM must be 1,048,576 bytes, CRC32 `d930dfc8`, SHA1 `f66cc955181720661a0334fe67fa5750ddf9758b`. The preparation script rejects different input before creating a payload.

The initialized program span is raw `[0x4000,0x764d0)`, 468,176 bytes. It is loaded at its original high-RAM address, `[0x06004000,0x060764d0)`. The original startup clears everything from `0x060764d0` through the end of high RAM, so the probe excludes those subsequently cleared bytes from the CD payload.

Only the four-byte pointer literal at raw `0x404c` / runtime `0x0600404c` changes:

| Property | Value |
|---|---|
| Original literal | `0x06000628` |
| Replacement literal | `0x002f10fc` |
| Private slot contents | `0x002f0200`, the report-and-stop handler |
| Original indirect call | `JSR @R3` at `0x0600402e` |
| Expected captured return address | `0x06004032` |

The original instructions are unchanged. Startup still performs its BSS clear and VDP1 memory clear, then issues that original indirect call. The replacement routes that call through a private slot rather than treating a retail BIOS instruction word as an ST-V function pointer. It does not patch the retail BIOS or pretend the missing service succeeded.

The transition first fills the two original clear regions with `0xa5a5a5a5`. This makes clearing measurable. At the trap it records the original register state, counts any nonzero longwords remaining in both regions, and hashes the program and retained retail BIOS RAM. It then loops at `0x002f0500` without returning.

## Memory ownership

All ranges below are half open.

| Use | Range |
|---|---|
| Program staging from CD | `0x00200000..0x002724d0` |
| Low-RAM transition page | `0x002f0000..0x002f1000` |
| Report and private service slot | `0x002f1000..0x002f1100` |
| Reserved low-RAM stack | `0x002fe000..0x002ff000` |
| Original initialized program destination | `0x06004000..0x060764d0` |
| Original BSS clear | `0x060764d0..0x06100000` |
| Retained retail BIOS RAM | `0x06000000..0x06004000` |
| Original VDP1 memory clear | `0x05c00000..0x05cc0000` |

The minimal Jo build disables low-RAM code and the dual-CPU module. The linker gate requires `__jo_low_work_ram_end == 0x00200000`. Files are size-checked before a bounded read to the owned staging addresses, then checked against their generated FNV values. No loader function is called after the high-RAM copy begins. All transition code, its literals, report and stack are in disjoint low-RAM ranges.

This arrangement is valid for this bounded probe. The complete original game also uses low RAM, so these addresses are not an allocation plan for the final game port.

## Hardware handoff

Before copying over Jo, the loader masks SH2 interrupts at level F, masks SCU interrupts, disables SCU timers, completes or terminates an existing SMPC INTBACK exchange, sends SSHOFF and verifies its completion response, stops VDP1 drawing, disables and waits for SCU DMA, and waits for and disables both SH2 DMA channels. It also enters manual framebuffer change at a fresh VBlank-out and waits for the requested change to settle. Stopping drawing alone does not stop automatic framebuffer swaps; the first captured run demonstrated that distinction. A failed wait or response records an error and stops before overwriting high RAM. The low-RAM transition changes the stack, purges/disables the cache, copies the program, primes the clear regions, and jumps to the original entry.

The original VDP1 clear spans 512 KiB of VRAM and the CPU-visible 256 KiB framebuffer bank. The second physical framebuffer is not a second contiguous CPU range. The state inspector checks the bank selected by `FBDrawWhich` after manual switching is settled.

The report retains the observed DMA and SMPC state and the completed-step bitmask. Interrupt masking does not make a claim about unmaskable events; this is a controlled startup experiment.

## Report contract

The report is 256 bytes at `0x002f1000`, using big-endian 32-bit words. `inspect_boot_state.py` contains the full named field map. Key fields are:

| Offset | Meaning | Expected at the boundary |
|---|---|---|
| `0x00` | Magic | `0x54574233` (`TWB3`) |
| `0x04` | Version | `1` |
| `0x08` | Phase | `6` |
| `0x0c` | Error | `0` |
| `0x1c` | Completed quiesce steps | `0x3f` |
| `0x20`, `0x24` | Retained BIOS hash before/after | Equal |
| `0x28` | Executed program hash | `0x30e69989` |
| `0x2c`, `0x30` | Nonzero BSS/VDP1 longword counts | Both zero |
| `0x34` | Memory validation bits | `0x0f` |
| `0x44` | Requested original ST-V service slot | `0x06000628` |
| `0x4c` | Retail word originally at that address | Observed, not a function-pointer assumption |
| `0x60` | SMPC command completion | `3` (SSHOFF) |
| `0x6c` | Settled manual framebuffer change request | `3` |
| `0x7c` | Files loaded from CD | `2` |
| `0x80..0xbc` | Original R0 through R15 | Captured before trap work |
| `0xc0` | Original PR | `0x06004032` |
| `0xc4` | Original SR | `0x000000f1` |
| `0xc8..0xd4` | GBR, VBR, MACH, MACL | Captured |
| `0xfc` | Private service pointer | `0x002f0200` |

Expected argument registers are R2=`0x002f10fc`, R3=`0x002f0200`, R4=`0`, R5=`0x05cc0000`, R6=`0`; SP is `0x002feffc`, accounting for the original startup's pushed PR. SR is F1 because the last original `TST` sets T while leaving the interrupt mask at F.

Phases 1–5 identify partial progress: loading, payloads ready, hardware quiesced, copying, and original entry running. A fatal handoff error sets phase `0x80000000 | error`. Hardware error codes `0x10..0x17` distinguish the SMPC/DMA waits and impossible transition return; `0x18..0x19` identify framebuffer handoff timing failures. Load errors `0x21..0x24` and `0x31..0x34` identify open, size, read or hash failure for the program and transition respectively.

## What this proves and leaves open

A passing captured-state inspection proves that this exact Saturn CD image loaded and executed the original startup through its first ST-V BIOS dependency, with measured clears and retained BIOS preservation. It does not prove a replacement for that service, correct subsequent SGL initialization, resource loading, interrupts, input, audio, or gameplay. The next original instruction path invokes a platform trampoline and the game's main entry at `0x06004108`; those dependencies are documented in the adjacent startup analysis.

Retail BIOS resident code occupies several addresses that the original game treats as ST-V service slots. Later work must provide a coherent resident layout or redirect those references systematically. Installing ST-V pointer words over retained retail instructions is not a valid way to extend this probe.
