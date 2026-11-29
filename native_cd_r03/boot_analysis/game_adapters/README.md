# Explicit cartridge-table and sound-wiring adapters

These adapters are derived from the supplied, SHA-256-gated World Cup program
`epr20819.24`. They are intended for the resident original-entry CD launcher.
Compiling and auditing them does not establish that the original game has run
through them; runtime evidence is recorded separately.

## Direct table reads outside the resource filesystem

The original routines at `06009ac8` and `06009aec` read odd bytes at
`22140001` and `22180001`. The EPR occupies the odd byte lane of the ST-V
cartridge, so these are raw EPR offsets `0xa0000` and `0xc0000`. They are
the `ACCT_TBL` and `CAPA_TBL` game tables, not Saturn backup RAM or files
in the cartridge resource directory.

The adapters read exactly 229,376 and 32,768 bytes, respectively, from the
existing `PROGRAM.BIN` CD file into the original `00200000` destination.
They require the expected 992-KiB program-file size and check the table's
FNV after the read. The payload builder must keep both table spans identical
to the source EPR. The original parsers at `0603fec0` and `06040044` then run
unchanged, including the original DMA to `002f7000` for CAPA.

The entry jump patches are 12 bytes, preserve PR, and are gated by exact
original entry bytes in `adapter_contract.json`.

## Sound reset wiring

The original sound initializer at `0605d450` loads the driver and uses
ST-V SMPC PDR2 bit 4 to hold and release the 68000. The same wiring does
not apply to a Saturn controller port. The replacement sends Saturn
SNDOFF (7) or SNDON (6), waits for SMPC completion and checks OREG31.
The existing driver upload, SCSP setup and original handshakes remain.

Only two original store opcodes change, from `MOV.B R0,@R1` to `JSR @R1`.
Their following instructions, which write the PDR2 software shadow,
become the call delay slots without changing their bytes. The literal at
EPR `5d614` changes from the physical PDR2 register to the bridge address.
The bridge preserves R0-R7, PR, SR, MACL and MACH explicitly; its C callee
preserves the SH ABI callee-saved registers. GBR is never changed. The
original function already saves its caller's PR, so the extra inner calls
do not lose the original return address.

The 52-byte `twc_game_adapter_report` records actual command and table
activity. Failures mask CPU interrupts and stop with a distinct error;
they never report successful data or sound initialization. This is an
initialization adapter, not a claim that audio playback has been tested.

Run `audit_adapters.py` to regenerate the source manifest, table constants,
and relevant disassembly. The source compiles as freestanding big-endian
SH-2 with no runtime/library dependencies beyond the independent CD reader.
The initial compile is 636 bytes of text and 52 bytes of BSS, with no warnings.

## Original SGL input packet formatter

The SMPC interrupt handler also has an independent arcade dependency.
`060628f8` reads five ST-V input bytes through the literal at EPR `629ac`
(`20400001`), then the unchanged routines `060629b0` and `060629f4` pack
them into SGL peripheral records. Feeding only the BIOS credit/input window
would leave this route reading an absent arcade I/O device on Saturn.

The native input component therefore owns a 12-byte `twc_jamma_mmio_shadow`.
The literal redirects to it; byte offsets 0, 2, 4, 8 and 10 represent the
original five odd-spaced ports. These bytes are the active-low complements
of the sampled logical ports and are initialized to `FF` before the game
starts. The original packet formatter and interrupt handler remain intact.
This patch belongs to the explicit native-input build option, not the
standalone sound/table option. The source audit verifies both the literal's
PC-relative reference and all five original byte-read instructions.
