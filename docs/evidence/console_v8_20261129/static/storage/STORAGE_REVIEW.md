# Console v8 settings and BIOS storage

Implemented files: `console_settings.c`, `console_storage.h`, `console_storage.c`,
`test_console_settings.c`, and `test_console_storage.c`, under
`native_cd_r03/original_boot/console/`. Shared twc_console.h, UI, kernel and build
configuration were not edited by this task. No commit or emulator run was made
by this agent. The earlier coinless input task has a separate evidence folder.

## Settings contract

Preferences are the existing 10-byte ABI: eight config bytes followed by signed
X/Y. Defaults are `01 01 01 01 01 01 00 00`, with X/Y=0. Validation bounds are
`[4,4,4,3,3,3,1,1]` exclusive for config0..7 and -16..16 inclusive for X/Y.

The 20-byte file is TWCO, version1, count8, signed X/Y at6/7, config at8..15,
and big-endian FNV-1a32 at16..19 over the first16bytes. The default golden packet
is `5457434f0108000001010101010100004cd45fcd`.

preferences_valid and decode return1 for valid data,0 otherwise. Decode leaves
the destination unchanged on any failure. Encode leaves output unchanged for
invalid preferences or null arguments. Defaults accepts a null destination as
a no-op. These helpers do not access hardware or persist anything.

## Storage contract

load(p) and save(p) return0 only on success; load returns1 when the file is absent;
all other failures are negative. A failed load preserves p, including failure
while restoring RESET after a successful read. Storage does not touch the
64-byte TwcConsoleState: UI owns status counters, defaults and applying config.

The backend initializes Saturn's own BUP driver for each operation, using only
device0 and partition0. Code occupies00210000..00214000. Work space is8312bytes
at00214000, ending00216078 within the reserved00216100 limit. The later Sega
STN-52 correction requires8312, not8192. Small metadata/buffers are static in
the transient overlay; neither large region is allocated on a game task stack.

BUP_Dir performs prefix search, so the backend requires exactly one record with
all12name bytes equal to `TWC98OPTION` plus NUL and datasize exactly20 before
calling the BIOS Read API, which has no destination length. Zero matches is
missing; negative/multiple counts or wrong metadata fail. New saves use the
BIOS overwrite check. Replacing an existing file requires a valid own packet.
No Format or Delete function slot is read or called.

Write success alone is insufficient: save also requires BIOS Verify, a fresh
exact-name/20-byte directory record, a complete Read and byte-for-byte equality.
The original pointer at06000354 is restored after initialization, on success and
all subsequent failure paths. Device statuses map to `-0x7200-status` and never
become success; unknown values outside1..255 are BAD_DRIVER.

### Corrected BIOS table location

An initial implementation incorrectly guarded the function-table pointer inside
LIB. The independent integration reviewer statically expanded the supplied BIOS
and proved that the library initializer stores its R4 workspace argument at
06000354: the function table is at WORK00214000. The parent integrator observed
BAD_DRIVER in the first integrated cold boot, consistent with this error.

The corrected guard requires exactly WORK's physical base, while the five
function pointers must point inside LIB. Only ordinary/cache-through aliases
are accepted; SH-2 purge/address-array/control regions are rejected before any
access or call. The independent `audit_bup_table.py` was inspected and rerun:6/6
checks pass against BIOS SHA256
`96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f`.
It expands only336bytes in memory and writes no ROM. `bup_table_audit.json` records
the exact wrapper/literal/instruction checks and five function addresses.
The test bus now models the actual WORK table location. RED and
GREEN logs for both corrections are preserved separately; no runtime error was
reclassified as success and no region boundary was widened without evidence.

## RESET and SMPC

The backend waits for SFbit0=0 and SR.PDEbit5=0 with the caller's IRQ state intact,
then saves SR, masks interrupts and rechecks both predicates. If a VBlank starts
INTBACK in that gap, it restores SR and retries. It never aborts INTBACK or
consults inactive Jo software flags. Both idle and completion waits are bounded.
The command is issued by SF1 then COMREG, and completion requires SF0 plus the
matching OREG31 code before restoring the full saved SR.

Before BUP_Init, a fresh status-only INTBACK uses IREG1/0/F0 and reads OREG0 bit6.
It then disables RESET with1A. The protection remains throughout BUP operations,
including Write. Cleanup sends19 only if RESET was originally enabled. An
already disabled reset button stays disabled. A failure to restore RESET returns
an error, even if the disk write had completed. The library pointer is restored
before attempting RESET cleanup.

The original SGL status handler accepts status packets and stores OREG0 in its
status cache. `storage_sgl_contract.json` contains seven exact EPR preimage checks
for that handler, startup status requests and the reset command table. This is
static compatibility evidence, not proof of integrated hardware timing.

## Test evidence

| Suite | RED | Final GREEN |
|---|---|---|
| Settings | Stub:1/4cases,103checks reached | 4/4cases,7,344checks |
| Storage | Stub:0/11cases | 11/11cases,142checks |
| Invalid SH-2 alias guard | Test bus caught attempted call through40012340 | Rejected before bus call |
| Actual BIOS WORK table | LIB guard rejected valid WORK and attempted invalid LIB table | WORK accepted; LIB base rejected |

Host tests compile C99/O2 with Wall/Wextra/Wshadow/Werror. A shadowed loop
variable in the settings test was renamed after the stricter compile found it;
no settings behavior changed. Tests cover every256value of each config byte,
every signed8 X/Y value, version/header/checksum/size corruption, unchanged
failure destinations, new/existing/full saves, missing files, foreign metadata,
write/verify/read errors, actual readback mismatch, BIOS address guards,
SF/PDE waits, the VBlank race, timeouts, RESET's two initial modes, cleanup
failures and reentry. The injected bus rejects device≠0, wrong names/sizes,
unprotected Init/Write and any lookup of Format/Delete slots.

## SH-2 size and stack

Both sources compile with m2/mb/Os/freestanding, function/data sections, and all
warnings as errors, using the project's GCC8.2.0. fstack-usage files are saved.

| Object | Text including rodata | Data | BSS |
|---|---:|---:|---:|
| console_settings |526|0|0|
| console_storage |1265|0|146|

Reported frames: transaction48bytes, decode32, saveentry8, find12, read4 and
smpc_command4. The conservative maximum chain belonging to these two modules is
88bytes. This excludes BIOS internals, interrupt frames and the UI/game caller;
the integrator must inspect the complete call chain/map. BSS buffers need normal
overlay initialization on every load; no initialized driver state is cached.

## Decisions and limits

- Save refuses to overwrite an existing incompatible/corrupt file. This protects
  another version or unknown data; an own corrupt file must be removed from the
  Saturn memory manager before creating a fresh one. Default does not bypass it.
- New-file metadata date is0. A validated existing file keeps its metadata.
- A hardware timeout while restoring RESET may leave RESET disabled; the API
  reports failure. It does not issue unsafe competing commands or fake success.
- The parent integrator owns BIOS/emulator/cold-save execution and the combined
  link map. Passing host tests and individual SH-2 objects does not prove that a
  save survives a physical Saturn power cycle.

## Primary references

- Sega [BUP ABI and directory behavior](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/prgg/sysg/bkup/hon/p02_11.htm).
- Sega [STN-52 work space correction](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/info/hon/stn52.htm).
- Sega [backup reset requirement](https://www.infochunk.com/saturn/segahtml_en/prgg/sysg/bkup/hon/p01_10.htm).
- Sega [SMPC command issuance](https://www.infochunk.com/saturn/segahtml_en/hard/smpc/hon/p02_20.htm).
- Sega [status-only INTBACK and RESD](https://www.infochunk.com/saturn/segahtml_en/hard/smpc/hon/p02_40.htm).
- Sega [capacity/status guidance](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/faq/prog/p05_10.htm).

Machine-readable details and exact commands: `storage_contract.json`,
`source_identity.json`, `host_results.json`, `sh2_results.json`, the RED/GREEN
result files and `storage_settings.patch`. BIOS code and ROM are not included
in the patch.
