# Checked RTC observation across synchronous CD loading

This source component implements a limited home-console loading policy for the
original World Cup '98 continuity guard. A qualified, successful synchronous
read can establish a new baseline for **one suspended observation**. It does
not change the physical RTC, original predicate, ordinary scheduler, private
frame clock, or the guard's rejecting branch. The existing diagnostic rejection
trap can remain installed while evaluating it.

The component has passed host tests and compiled for SH2. It has **not itself
been executed on Saturn or in the emulator** at this checkpoint. Integration
and runtime evidence belong to `original_boot`. A trace-only integration calls
`twc_rtc_guard_begin()` and records samples; it must never call `end()`.

## Exact contract

| Gate | Required value or behavior |
| --- | --- |
| Guard task | Fixed TCB `06078108`; high status halfword `0080` |
| Saved context | SP `060c4be0`, task entry `06036b78`, stack lower bound `060c4800` |
| Audited frame identity | Saved PR `06036b9a`, saved R14 `0607651c` |
| RTC pointer | Word at `0607651c` must equal `0605e15c` |
| RTC sample | Byte at fixed address `0605e162`; pointers are compared, never followed |
| Entry values | Full saved R13 and current RTC must both be valid BCD seconds `00..59` |
| Entry predicate | Current tens digit is the saved tens digit or its immediate successor, wrapping `50` to `00` |
| Exit | Read result is zero; the same audited identity fields and unchanged full saved R13 still match; exit RTC is valid BCD |
| Only permitted write | Zero-extended exit BCD seconds to saved R13 at `060c4be8` |

The low task countdown can change without invalidating identity. R8–R12 are
not compared; this is **not a claim that every saved frame byte is unchanged**.
In particular, saved R9 may name the diagnostic rejection stub rather than the
original slave submitter. Every access is to a fixed audited RAM address. A
changed saved SP or RTC pointer is never used as a dereference target.

The cookie packs the sampled previous byte in bits0–7, entry RTC in bits8–15,
and eligibility in bit16. If eligibility is clear, the low16 bits are only raw
diagnostic samples and do not certify an identified frame or valid RTC. The
caller keeps this unchanged cookie on its own stack for exactly one synchronous
operation. Cookies cannot be saved for later, reused, or paired across nested
or asynchronous calls.

The inspected CD path never resumes the original cooperative scheduler. The
guard therefore remains suspended while the loading process blocks; original
interrupts may still update the RTC status byte. This is the bounded
non-reentry assumption described in `../rtc_guard/CAUSAL_REVIEW.md`. Adding a
scheduler callback to CD polling would require reviewing this interface again.

## Why entry and exit are both checked

A successful read must not erase an already failing guard condition. Entry
therefore checks the original valid-BCD predicate before arming the cookie.
Failed reads, invalid BCD, a changed frame identity, a changed saved R13, or a
pre-existing rejection cause no write. Omitting `end()` causes no write. The
original unchanged-seconds retry remains a non-rejecting entry state; a zero
seconds value is a valid armed cookie because eligibility has its own bit.

This policy pauses only this continuity observation during the qualified
blocking operation. It does **not validate elapsed RTC time against VBlank
counts**. Seconds alone cannot distinguish a backwards clock adjustment from a
minute wrap or a longer delay during I/O. A valid adjustment inside that interval
can therefore be rebased. The component must not be described as preserving all
original clock-fault detection during loading. Invalid BCD is never normalized.

Shifting the previous seconds by a measured delta was considered and rejected
as an equivalent implementation: the original tens-digit predicate is not
translation invariant. Previous `00`, entry `19` passes; after one second,
shifting the previous value to `01` still makes exit `20` fail. An explicitly
checked boundary rebase has unambiguous behavior and leaves later observations
outside I/O to the original predicate.

## Verification and native footprint

Run from any working directory:

```sh
python3 native_cd_r03/boot_analysis/rtc_guard_contract/build_verify.py
```

`--sh-cc`, `--cc`, `--epr`, and `--output` override local paths. The verifier
uses the supplied program only to check identity and source provenance. It
creates small build intermediates in this directory and does not change game,
kernel, or disc images. No ROM bytes are included in the JSON reports.

The exact compiler command and source hashes are in `verification.json`.
With the current Jo Engine GCC8.2 SH2 `-m2 -mb -Os` flags:

| Component | Code plus literals |
| --- | ---: |
| Shared identity check | 120 bytes |
| Read-only `begin()` | 128 bytes |
| Mutating `end()` | 88 bytes |
| Both entry points | 336 bytes |
| Trace-only `begin()` plus identity | 248 bytes before final link |
| Resident BSS | 0 bytes |

The caller needs a four-byte cookie on its existing stack. Caller instructions,
trace records, alignment, and final garbage collection affect integrated size;
these are object section measurements, not a claim that the current kernel's
36-byte spare area is sufficient.

The host suite passes52 named cases and196 invalid exit-byte cases, totaling
1,517 assertions. It verifies mutation scope, the complete old word, the entry
predicate (including same-decade backwards values that the original accepts),
minute wrap, failed I/O, all identity gates at both boundaries, changed saved
R13, zero seconds, consecutive reads, and an unrelated rejection after I/O.
It does not emulate the SH2 instruction stream.

## Nonmutating causal trace

Keep an explicit trace report version/mode. Reusing old fields must never make
an inspector label a frame counter as an LBA or checksum. For each operation,
preserve file identity, caller, destination, size, completion status, entry
cookie, and entry/exit native frame counts. Record the entry and exit RTC bytes
once each. A useful compact encoding is:

- previous saved R13: high byte of a packed record word;
- entry and exit RTC: its middle two bytes;
- reader kind and eligibility flag: its low byte;
- two existing record words: entry and exit frame counts.

Publish successful completion last so a partial record is distinguishable.
The global real LBA can remain available separately. Directory search and file
transfer should share the same boundary if both can block. Direct CAPA/ACCT
table reads bypass `read_file`; either instrument their own boundary or state
that the first file-wrapper trace excludes them. Per-file FNV is diagnostic in
this kernel and can be omitted only in the explicitly marked trace profile.

To attribute a rejection to a specific blocked operation, the trace should show
an eligible exact frame at entry, that same saved comparison still suspended
at exit, a valid RTC progression crossing beyond the original allowed tens,
and a matching subsequent rejected guard call. Entry/exit frames establish that
interrupt time continued; they do not alone prove every RTC update was correct.
The existing run08 proved the rejecting call and intact code, but did not record
the individual I/O interval, so it does not supply that final per-read witness.

## Provenance and redistribution

This authored C implementation is derived from the behavior of the user's
hash-verified program and contains no extracted instruction or asset payload.
`source_provenance.json` records exact hashes and audited ranges. The inspected
native source is original work for this port; there is no copied third-party
implementation in these files. Respect the repository's license and local
input preparation rules; the original program itself is not redistributed.
