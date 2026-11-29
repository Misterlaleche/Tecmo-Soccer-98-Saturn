# Independent review of the title-to-selector increment

Review date: 2026-11-29. Base commit: `b41a8fb0fd2452af26d38d7762b091bd742d9044`.

## Disposition

No material production-code defect was found in the reviewed increment: the
96-sector bound, data-only all-partition selector reset, and eight byte-sized
root-sector hints. The changes preserve the public ABI, explicit failure paths,
bounded ISO parsing, exact-copy contract, and fixed resident reservation.

This is approval of the reviewed code and its current host/static evidence.
The combined candidate's emulator acceptance is pending at this report's first
issue. The user's physical Saturn confirmation applies to frozen v6, not to
either new candidate. The report makes no full-match or physical timing claim.

## Independent verification performed

`host_verification.json` records new executions of the current production C,
compiled with `-O2 -Wall -Wextra -Werror`, AddressSanitizer and
UndefinedBehaviorSanitizer. All compiles and runs exited zero, with no sanitizer
output. Leak detection alone was disabled for the execution environment.

| Host fixture | Checks | Failures |
| --- | ---: | ---: |
| Hardware register/event model | 542 | 0 |
| Burst reader, byte contents and bounds | 115 | 0 |
| Directory parser and hint behavior | 68 | 0 |

These are 725 assertions in host fixtures, not 725 physical-device tests.
Coverage includes the configured maximum, illegal spans, destination guards,
partial/unaligned copies, multi-burst failures, event races, interrupt-state
restoration, inherited partition occupancy, collisions, retained independent
hints, bounded wrap/misses, invalid records, transport failures, all eight
buckets at relative sector 31, and reset to a smaller/different root.

`verify_artifacts.py` performed read-only checks of the three frozen builds;
its results are in `artifact_verification.json`. It independently:

- Parsed actual big-endian SH ELF sections and symbols, matched every manifest
  symbol to the ELF, and matched KERNEL/TRANSFER exports to initialized sections.
- Verified resident end and private-window addresses without changing limits.
- Reconstructed PROGRAM from the hash-gated World Cup EPR using every declared
  patch; checked each original byte, replacement, and declared symbol target.
- Verified payload hashes and both candidates' frozen identity inventories.
- Compared all 234 combined-candidate resource files to frozen v6 byte for byte.

| Build | Initialized KERNEL | Resident end | Margin before `0x06003d00` |
| --- | ---: | --- | ---: |
| Frozen v6 | 9,168 bytes | `0x06003cd8` | 40 bytes |
| Cap 96 plus all-partition data reset | 9,168 bytes | `0x06003cd8` | 40 bytes |
| Above plus eight XOR-keyed hints | 9,192 bytes | `0x06003cf4` | 12 bytes |

The isolated cap/reset candidate changes exactly four initialized-kernel bytes
and preserves PROGRAM and TRANSFER byte for byte. The combined candidate moves
internal data addresses; its regenerated patches and ELF-derived symbols agree.
Both candidates retain report version 5, size 208, 62 declared program patches,
and 234 resource files. The 12-byte margin is real but leaves little room for
future growth; the existing linker assertions still enforce the limit.

## CD protocol and reader reasoning

The reviewer independently opened Sega's CD communication manual, preserved
by the Exodus archive. Section 8.2.5, function 5.9 documents selector-reset bit 2
as erasing all partition data; connector and filter resets use different bits.
Consequently `0x4804` matches the stated data-only intent. It relies on the
existing exclusive-owner contract, which excludes SDK or interrupt-side CD
consumers after takeover.

Section 8.2.6, function 6.1 gives 200 total sector slots and 24 partitions. That
is total capacity, not a guarantee that every runtime state has 200 slots free.
The 96-sector choice leaves nominal headroom and explicitly clears inherited
partition data. It does not measure internal CD-block reservations. A lack of
capacity retains the bounded timeout/error behavior rather than authorizing an
incomplete FIFO read.

The GETDEL documentation takes an explicit range and gives no 32-sector limit.
The driver still waits for exactly the requested count, performs the bounded
FIFO copy, and completes DataEnd. Its unchanged sector/DRDY/EHST waits remain
distinct from the protected command/response section. Host tests establish the
modeled ordering and failure paths; they cannot establish hardware timeout
margins.

Primary sources:

- [Sega selector functions, 8.2.5 / 5.9](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/prgg/sysg/cdif/hon/p08_15.htm)
- [Sega buffer information, 8.2.6 / 6.1](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/prgg/sysg/cdif/hon/p08_16.htm)
- [Sega buffer I/O, 8.2.7 / 7.4](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/prgg/sysg/cdif/hon/p08_17.htm)

The hint array stores only relative sector starts. Validated root length is at
most 65,536 bytes, so each value is in 0..31. It is initialized/reset completely,
and only successful exact-name matches update it. Reading `name[1]` occurs after
bounded nonempty-name validation; a one-character valid string includes that
terminating byte. Collisions change scan order, while the original per-record
checks and one-root traversal bound remain in force. Absolute root/file LBAs
remain 32-bit. A remount still requires the existing reset operation.

## Evidence analyzer review and isolated emulator result

The reviewer read `analyze_transition.py` and its saved-state inspector, then
reran the analyzer against the frozen cap-96 states, receipts and observer logs.
`cap96_reverified.json` passes all 48 checks and reproduces all substantive
fields of `cap96_verified.json` exactly. No emulator was launched by this
reviewer. This revalidates recorded emulator evidence rather than creating a
second independent execution.

| Observed transition quantity | Frozen v6 | Cap/reset candidate |
| --- | ---: | ---: |
| Native periods from accepted START to original selector input wait | 972 | 880 |
| Ordered requested files | 11 | 11 |
| Logical requested bytes | 1,509,120 | 1,509,120 |
| CD sectors read | 776 | 776 |
| Hardware batches | 72 | 58 |
| CD commands | 1,064 | 1,008 |

The 92-period reduction is 9.465% for this recorded, matched workload. At an
illustrative 60 Hz those central observations are about 16.20 and 14.67 seconds.
The two acceptance observations have main-loop count 481 and reach the same
`[0,15]` team pair. These are emulator-native counter comparisons, not elapsed
physical Saturn/MODE times or host-wall-clock timings.

The analyzer correctly labels missing completed-file FNV samples. Baseline has
9 of 11 observed; the isolated cap/reset candidate has 8 of 11. Its unobserved
ones are `SE_06.BIN`, `SE_06.SEQ`, and `CUP_CEL.DAT`. All observed completed FNVs
match their frozen source files. Vacuous “every observed” checks do not claim a
missing observation exists. Ordinary runtime `read_file` calculates/reports FNV
but does not compare it to an expected source hash; table adapters have their
own expected-hash rejection. Delivery text should preserve that distinction.

The isolated candidate's `right_acceptance` field is null. It has reached the
unchanged original selector input wait, but this report does not claim a fresh
Right-button acceptance test for that isolated run. Final combined acceptance
should be reported from its own navigation/confirmation evidence.

The observer reads one MiB of process memory without stopping emulation.
Consequently the report's “observed brackets” are sampling intervals, not
rigorous worst-case bounds on an atomic event timestamp. Its existing
asynchronous-observation limitation is appropriate; summaries should use
“observed native periods” and avoid presenting those values as exact call
timestamps.

## Performance tradeoff to retain in the delivery report

The actual-C ISO replay supplied by the lookup reviewer shows a local workload
tradeoff. Adding the selected hints reduces this transition's metadata reads
from 32 to 20, but increases pre-title metadata reads by nine.

| Replay scope | Frozen v6 | Cap/reset only | Combined |
| --- | ---: | ---: | ---: |
| Pre-title batches | 44 | 35 | 44 |
| Pre-title sectors | 501 | 501 | 510 |
| Title-to-selector batches | 72 | 58 | 46 |
| Title-to-selector sectors | 776 | 776 | 764 |

These replay counts are workload predictions; combined elapsed improvement
must come from its own emulator observation. The change should be described as
targeting the requested title-to-selector wait, without a general claim that
every lookup or cold boot is faster. The current architecture and state docs
still describe the older v6 checkpoint and should receive a new current-status
section before release, retaining historical identities and observations.

## Reviewed identities

- v6 BIN: `fabd1bc77da8c3883618a3815b25e87b80a7ba3e4cbb460dfb060f3df2ed8608`
- v6 KERNEL: `1be4fc0dd3259211d282c57aecefce9625766e2dace8bb02ebb42b9cad01170c`
- Cap/reset BIN: `a8e1af5a5d1469cf0f8bbee0f142904b53096fc74f58a464c5d0a89cd8be3466`
- Cap/reset KERNEL: `8e5c2cc294d44a0633138afc13e775fc3a8dda06228897f24d53e2ff4d9e8a69`
- Combined BIN: `66d46cf3baf13e7c1397d2a7976631232a3c0b34f6f32b1a412cb2300e98fba6`
- Combined KERNEL: `6cde91f25de8bbc3b0bccde8cb43703297745f712369d19581215aeba6424426`

Production sources, frozen builds, and captures were not modified by this
review. Review outputs are confined to `independent_review/`.
