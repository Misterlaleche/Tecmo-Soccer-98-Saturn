# CD burst protocol review — 2026-11-29

## Recommendation

Use `TWC_CD_BATCH_SECTORS = 96u` and replace the existing per-burst
`command(0x4800, 0, 0, 0, ESEL)` with
`command(0x4804, 0, 0, 0, ESEL)`. Keep all other waits, exact-count checks,
overflow/capacity checks, report fields, diagnostics, and finite PLAY behavior.
The 32-sector limit is a software policy, not a Sega GETDEL limit.

This is an isolated candidate recommendation, not a claim of device execution
or physical timing. No production sources, frozen discs or states were changed
by this review. The parent subsequently integrated and independently checked
the selected candidate.

## Primary Sega protocol sources

These are Sega-authored manuals/FAQ preserved by mirrors, not emulator behavior.

| Topic | Source and precise section | Consequence |
| --- | --- | --- |
| Shared buffer capacity | [CDC function details 6](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/prgg/sysg/cdif/hon/p08_16.htm), §8.2.6, `CDC_GetBufSiz` / function 6.1 | 200 total sector slots, shared by 24 partitions. The free-size remark explicitly warns that the system can be using sectors; 200 total must not be treated as an unconditional current free count. |
| Buffer usable data | [Sega program FAQ](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/faq/prog/p03_10.htm), “Please tell me how to use CD buffer effectively” | Describes 200 sectors as the application data-area maximum and gives a resident 200-sector example. This supports a maximum capacity, not a guarantee that every state has 200 free slots. |
| Data-only all-partition reset | [CDC function details 5](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/prgg/sysg/cdif/hon/p08_15.htm), §8.2.5, `CDC_ResetSelector` / function 5.9 | Reset flag 0 clears only the named partition. Bit 2 clears data in all partitions; the partition argument is ignored for nonzero flags. Connector and filter reset flags are separate bits 3–7. Therefore0x4804 clears all partition data while preserving filter settings/connections; it is not0x48fc and is not a CD-block soft reset. |
| GETDEL range | [CDC function details 7](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/prgg/sysg/cdif/hon/p08_17.htm), §8.2.7, functions 7.1/7.4 | GETDEL accepts a specified sector position/count. No 32-sector cap is documented. Sector length must stay unchanged during transfer. Terminating an incomplete GETDEL still erases its entire requested range; exact transfer bounds matter. |
| Partition bounds | [CD block structure](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/prgg/sysg/cdif/hon/p05_10.htm), §5.3.4(4–5) | Out-of-range, zero-count and empty-partition accesses return WAIT. Obtain the partition sector count before access. CSCT can represent discarded data and cannot alone authorize a read. |
| Completion and command timing | [Communication with CD block](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/prgg/sysg/cdif/hon/p03_10.htm), §§3.2–3.4 | Serialize commands sharing end flags. Protect command/response; use HIRQ events rather than continuous command polling. Wait for DRDY, transfer through the FIFO, then finish with DataEnd. Documentation specifies timeout conditions, not a portable wall-clock value for this driver's software loop. |
| Finite PLAY and a full buffer | [CD drive](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/prgg/sysg/cdif/hon/p04_10.htm), §§4.1.2(3),4.2(1–4,7) | Drive commands go through BUSY; PLAY can involve SEEK. Finite nonrepeating playback reaches its end and pauses. A full CD buffer pauses reading and resumes when space is freed. No fixed millisecond seek cost is established here. |
| Speed initialization | [CDC function details 1](https://docs.exodusemulator.com/Archives/SSDDV25/segahtml/prgg/sysg/cdif/hon/p08_11.htm), §8.2.1, `CDC_CdInit` / function 1.7 | The later manual identifies zero speed bits as maximum speed, currently 2x; speed changes on reaching PAUSE. CD-DA automatically uses 1x and restores the prior data speed on returning to CD-ROM. Do not assume an inherited 1x state. |

The older [ST-162-062094 manual](https://antime.kapsi.fi/sega/files/ST-162-062094.pdf)
corroborates the buffer/protocol model; §3.2, printed page 29, gives the
event-polling and command-rate rules. Its older initialization-bit description
differs from the later manual, but zero speed bits select 2x in both. No added
speed-setting command is recommended.

## Capacity and ownership after the frozen Jo loader

The installed Jo source uses filter 0/partition 0 throughout. More significantly,
the frozen B executable was statically disassembled: `_jo_cd_init` at
`0x060065a0` calls commands0x0400 (CR 4=0x050f),0x6000,0x48fc,0x0200,0x4601,
and0x3000. `frozen_jo_cd_init_disassembly.txt` records the calls and resolved
literal addresses. The0x48fc return is not checked. Normal initialization
therefore clears all partitions, but a strict independent capacity argument
must not rely solely on that unchecked SDK call.

Our previous0x4800 only cleared partition 0. The proposed0x4804 explicitly removes
all inherited partition data under the resident driver's exclusive-ownership
contract. It does not clear filter conditions or connectors and uses the same
existing ESEL serialization and failure path. It also does not claim to remove
every transient internal CD-block allocation. At 96 sectors the request leaves
104 slots relative to the published total; this is conservative headroom, not a
measured free count or a documented 104-sector system reserve. The manual does
not specify a universal maximum internal reservation. A permanent competing
owner would invalidate this design at any cap and must not be introduced.

There are no SDK calls, MPEG consumers, other partition owners or interrupt-side
CD commands after takeover in this component's contract. Interrupts can run
during sector/DRDY/EHST waits and the FIFO copy, but may not access CD commands.
Adding concurrent CD consumers would require a different ownership contract.

## Bounded behavior and timeout assessment

The reader already copies aligned whole-sector bursts directly to the caller's
validated destination. Its 2 KiB scratch remains only for partial or unaligned
sectors. Raising the cap allocates no buffer and changes no public ABI.
At 96 sectors the FIFO loop is 49152 32-bit reads /196608 bytes; the same 32-bit
arithmetic and prevalidated full LBA/destination span remain sufficient.

`WAIT_LIMIT=12000000` limits each individual wait, not the entire batch. Each
successful CSCT iteration restarts that wait; the 1200-event cap also stays
unchanged, comfortably above 96 ordinary arrivals. Larger batches therefore do
not require multiplying the timeout. DRDY/EHST processing time can depend on
hardware and sector count; host tests cannot certify its wall-clock margin.
An insufficient-free-space case pauses before reaching the exact requested
count, then exits through the existing bounded sector timeout without FIFO
access. The tests exercise this failure explicitly.

The finite PLAY requests exactlyn sectors and the driver still requires
`last_r4 == n` before GETDEL. Keeping playback alive between API calls would
allow prefetched sectors beyondn, so it is not compatible with this unchanged
invariant. A later streaming design needs explicit stream range/FAD state,
bounded prefix drains, safe invalidation and sequencing. Simply removing RESET
or accepting arbitrary `available >= n` would discard a current safety property.

## Exact size evidence

`run_size_experiment.py` recompiles only the two backend objects, then relinks
against frozen B objects with the original linker assertions. The 32-sector
control reproduces the frozen initialized kernel byte-for-byte:
`1be4fc0dd3259211d282c57aecefce9625766e2dace8bb02ebb42b9cad01170c`.

Caps 32,64,96,127,128,180,200 all produce hardware text 1000 B, reader text 1374 B,
initialized kernel 9168 B, resident end0x06003cd8 and 40 B margin. All-data-reset
variants 96/128/180 have those same sizes. Cap 96 plus0x4804 changes exactly four
bytes relative to frozen B, with no address shifts:

| Address | B | Candidate |
| --- | --- | --- |
|0x06001595|0x20|0x60|
|0x0600159b|0x20|0x60|
|0x06001aad|0x1f|0x5f|
|0x06001c03|0x00|0x04|

Candidate initialized-kernel SHA 256:
`8e5c2cc294d44a0633138afc13e775fc3a8dda06228897f24d53e2ff4d9e8a69`.
See `size_results.json` for every isolated comparison.

## Workload prediction, not a timing result

The transition agent supplied 11 observed file sizes totaling 1509120 logical
bytes:744 payload sectors. Frozen B adds 32 metadata sectors, giving 776 sectors
and 72 batches. Observed 1064 commands equals 776 +4×72 exactly: one count query
per sector, plus RESET/PLAY/GETDEL/END per batch.

| Cap | Payload batches | Total batches with unchanged metadata | Predicted commands under same event behavior |
| --- | ---: | ---: | ---: |
|32|40|72|1064|
|64|30|62|1024|
|96|26|58|1008|
|128|25|57|1004|
|180|23|55|996|
|200|23|55|996|

Thus 96 removes 14 finite playback cycles and 56 commands; it captures 14 of the 17
possible burst-cycle savings through 180. The 138-sector TEXGM and 268-sector
MOTION payloads benefit further at 180, but the extra gain is only three cycles
for this complete transition. Reading the same bytes still costs the same
ideal media-transfer time. Any elapsed improvement comes from reduced
restart/seek/command overhead and must be measured. Small files and all 32
metadata reads are unaffected by this burst change.

## Tests and combination review

`integration/tests.patch` contains repository-ready `test_cd_hw.c` changes and
the new `test_cd_burst_reader.c`. At 96 they pass 542 register-model and 115 reader
checks. The original 35 directory checks also pass for cap 96 alone. The model
retains stale DRDY/EHST, exact count, final-arrival race, timeout/reject, saved-SR
and unmasked FIFO checks. New cases cover the configured maximum, zero and
oversized batches, legal/illegal final LBAs, coalesced arrivals, destination
guards, cap±1 and multiple bursts, tails, unaligned prefixes and failure before
copying a later burst.

The capacity fixture places enough data in another partition to leave only
n−1 free slots. The candidate clears it and succeeds. A mutant changing ONLY
0x4804 back to0x4800 fails the new inherited-partition assertion (exit 1) and
never reads FIFO data. Results are in `integration/verification.json`.

The byte 8_xor lookup candidate has no buffer-protocol conflict: it stores
relative sector hints in host RAM, and every lookup still reads and validates
directory bytes. Its 0..31 hints fit in a byte under the existing 64 KiB root
limit; all eight are reset; collisions change the starting point, not equality
or bounded scan checks. Reading name[1] follows nonempty-name validation and
does not extend the prior bounded name scan. Independent combination linking
gives 9192 initialized bytes, end0x06003cf4,12 B margin and kernel SHA 256
`6cde91f25de8bbc3b0bccde8cb43703297745f712369d19581215aeba6424426`.
The 115 reader checks pass. Two historical directory scan-order expectations
required colliding family-name fixtures; the lookup agent preserved those
assertions rather than removing them. The adapted 64-case family-hint model independently passes with the cap96
combination under AddressSanitizer and UndefinedBehaviorSanitizer. LeakSanitizer
is disabled because this execution environment uses ptrace and rejects it;
this does not disable address or undefined-behavior checks. Device timing and
physical acceptance remain outside every host/static result here.

### Parent integration result received

The parent reports that the complete combined build frozen at
`/tmp/tecmo-title-select/build_combined` reproduces this review's isolated
combined kernel SHA256 exactly (`6cde91f25de8bbc3b0bccde8cb43703297745f712369d19581215aeba6424426`).
Its current directory model passes 68 checks; the prior global-hint reader
fails the two intended family-retention checks. These are parent-reported
integration results, distinct from this reviewer's independent 64-case
ASan/UBSan run and 115-case burst-reader run.
