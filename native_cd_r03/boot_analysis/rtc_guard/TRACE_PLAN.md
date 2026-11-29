# Minimal pre-wipe trace and bounded loading-policy options

## First experiment: one literal, zero resident growth

The trace replaces only raw EPR longword `0x36ca8`, originally `0605a4f0`, with
the newly linked address `_twc_service_stubs + 16`. The existing third compact
stub is the unused diagnostic marker for slot `0x630`. This is explicitly a
borrowed marker, not evidence that the game called BIOS service630.

`check_trace_contract.py` checked the exact EPR hash, the retained rejected-path
bytes, the unique PC-relative reference over initialized raw `[4000,fc000)`,
and the current kernel stub bytes. It produced `trace_contract.json`.

| Item | Exact value |
| --- | --- |
| Literal raw offset | `00036ca8` |
| Expected bytes | `06 05 a4 f0` |
| Only MOV.L reference | `06036b80`, opcode `d949`, loads R9 |
| Rejected path retained | `06036bca..06036bd4`: `d53a 490b 6453 afdb 0009` |
| Original rejected JSR | `06036bcc`; delay slot copies R5 to R4 |
| Expected trace PR | `06036bd0` |
| Expected trace report call PC | `06036bcc` |
| Expected report phase/marker | phase255, slot`06000630` |
| Target stub prefix | `2f06 e00c`, followed by BRA and NOP |

The original guard still evaluates the original predicate. Its rejected path
now reaches the existing terminal assembly trap on the master CPU before any
slave command is submitted. The kernel image need not gain code or data.
The old destructive callback remains in the source image, but this diagnostic
path never queues it.

### Preserved evidence and ABI

The assembly trap uses R0–R3 as scratch and preserves R8–R14. Therefore the saved
master R13 still contains the old seconds, and R14 remains `0607651c`. The trap
records the entering R0, which is the high nibble of the current RTC seconds
used by the rejecting comparison. Its R4/R5 arguments remain `06036bd4`, the
original callback pointer. Existing filesystem counters, file-log records, CD
status and private frame/clock state remain inspectable.

The full RTC seconds at `0605e162` are a status-buffer observation at capture.
An interrupt could update that byte between the comparison and the trap's SR
mask; do not silently substitute it for the compared high nibble retained in
`trap_r0`. The old seconds plus that high nibble suffice to reproduce the
predicate. The trap records the pre-trap SP, SR, GBR and VBR and then masks
interrupts. It is a terminal diagnostic, so no returning-call register contract
is claimed.

Do not write trace data over `002fe000` merely because it was the loader report:
the original game can reuse low work RAM after takeover. The existing resident
report avoids adding another unproven memory reservation.

## Adaptation after the trace: compensate only an observed CD interval

The first trace must be captured and independently checked before enabling a
behavioral adaptation. Two alternatives were considered:

1. **Checked boundary rebase of the suspended RTC guard.** At a successful
   synchronous read boundary, adjust only this coroutine's saved old-seconds
   value. All normal observations and the rejecting branch stay original. This
   uses no permanently allocated extra game register, but requires a carefully
   validated write to the game's saved coroutine frame.
2. **Completed-read epoch consumed by the guard.** The guard could retain the
   last observed CD epoch in its otherwise unused R8 and reset its RTC baseline
   when that epoch changes. A token consumed only on rejection is incorrect: it
   can remain stale and excuse an unrelated future violation. Even consuming
   it on every fresh baseline does not prove the violation began during CD I/O.
   This also needs more original guard instructions to change.

The first alternative is the stronger bounded policy, provided it checks both
entry and exit. A successful read alone is insufficient authorization to erase
an already existing guard failure.

### Required entry/exit contract

At CD-read entry:

- Identify process13 at TCB`06078108`; require its ordinary suspended status
  `0x0080`, saved SP`060c4be0`, saved PR`06036b9a`, and the expected guard frame.
  The original process creator takes this process's stack top from its table;
  the yield saves exactly32 bytes. Do not follow an arbitrary captured pointer.
- Require valid BCD seconds0–59 for saved R13 and current RTC. Preserve invalid
  values as an explicit error or uncompensated guard failure.
- Evaluate the **original predicate at entry**. If it already rejects, do not
  arm compensation. No later successful file read can clear that failure.
- Snapshot the saved old-seconds word and enough frame identity to ensure exit
  is still updating the same suspended comparison. Record entry RTC/frame and
  file-operation identity for the causal trace.

After successful CD completion:

- Revalidate the same suspended frame, unchanged saved R13, valid exit RTC, and
  the armed entry condition. If any condition fails, do not rebase.
- Write the zero-extended exit BCD seconds to the saved R13 word only. This
  establishes a fresh comparison baseline after the explicitly blocked I/O
  interval. It does not alter the physical RTC, shared SMPC status, private
  credit clock, remaining saved registers or guard branch.
- Preserve a counter/record of the compensation so a stable run can prove when
  the adaptation was used. A failed CD read must never grant compensation.

Without CD I/O the original guard must behave exactly as before. Consecutive
reads can each establish a new checked boundary; unrelated processing time
between reads is not covered. The policy explicitly treats time while the game
is synchronously loading as paused for this one continuity observation. It does
not pretend that the original cartridge made those delayed observations.

The sibling `boot_analysis/rtc_guard_contract` owns independent contract cases
and footprint review. No compensation implementation has been bound into the
original program by this folder. The loader/build owner controls the trace
patch and subsequent integration.
