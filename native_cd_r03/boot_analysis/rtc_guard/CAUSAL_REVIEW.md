# Source review after the actual rejected-branch trace

## What run08 established

The captured trace reached the original rejected RTC submission at
`06036bcc`, return PC`06036bd0`, before enqueuing the destructive slave callback.
The master retained old seconds`45`; the compared current tens digit was`20`,
and the captured complete RTC seconds were`22`. Both original callback arguments
were`06036bd4`. All initialized resident-kernel bytes remained unchanged.

The independent verification is
`original_boot/evidence/run08/rtc_trace_verification.json`: 14 checks passed.
State SHA-256:
`6b462ba71d416d11837919815739d53f14a1fc2704f9b14def723760ba0b52ea`.
Disc SHA-256:
`8de02b7e6ddbeb6c9cf8035d9faffe9dea273a2d5d89072e5f4acfacc475ee23`.
Manifest SHA-256:
`b22e703f07f175514f4a483d0d476329e2e5f081f2e39cacb6b5d6419c164682`.

The report records24 completed file reads, including22 ordinary reads and two
protected-reader replacements. This establishes the actual destructive decision
after successful original-program loading activity. It does not by itself time
the individual I/O interval during which the RTC observation became stale.

## Why synchronous loading can suspend this guard

The original scheduler at`060053e0` is cooperative on the master CPU. It scans
process records sequentially. For a record with status`0080`, instructions
`06005414..06005424` decrement the wait count and call resume routine`06005600`
only when the count reaches zero. Newly created status`00a0` records start through
`060055b8`. Both paths switch execution to a process context; the scheduler
continues to its next process only after that context yields or returns.

The guard yields through`06005634`. That routine saves R8–R14 and PR (32 bytes),
stores its process SP at TCB+4, marks the process waiting, then restores the
scheduler stack through`06078290`. The guard is process13, TCB`06078108`, with
its suspended comparison frame at`060c4be0` and saved PR`06036b9a`.

The native replacement path is synchronous:

`kernel.c:read_file` → `twc_cd_find_root` → sector reads, then
`twc_cd_read_bytes` → `twc_cd_read_at` → `twc_cd_hw_read_sectors`.

Those functions contain bounded parsing/copy loops and CD-register polling.
`twc_cd_hw.c:command` also calls `pace`, which waits for VBlank or a bounded set
of HBlank periods. This entire inspected call chain has no callback into the
original scheduler, no call to`06005600` or`06005634`, and no process-context
stack switch. Consequently the loading process retains the master execution
context until the read returns; the sequential scheduler cannot advance the
waiting guard in the meantime.

Interrupts are a separate path. The original INTBACK handler continues to copy
SMPC status and the seven RTC bytes (`060628bc..060628d4`). The original VBlank
path calls its user callback through GBR+`0340`, then native service610; it
restores the interrupted context afterward (`0605e776..0605e79e`). In the intact
run07/run08 states, the callback cell`060fff40` is still`0605e9f0`, an RTS/NOP
leaf. The native610 bridge polls/publishes input and advances private state; it
does not call the game scheduler. Thus the observed interrupt route updates
time/input without resuming the guard coroutine.

Run07 confirms the split: current TCB`06078048` is process1, while process13
retains old seconds`31` against current RTC`54`. Run08 later stops with current
TCB`06078108`, as expected when that guard finally resumes and rejects.

This is a bounded source-path argument, not a claim of complete recovery of
every possible indirect callback in the game. A later port change that adds
scheduler callbacks inside CD polling would invalidate the non-reentry
assumption and require a new review.

## Review requirements for the entry/exit helper

The proposed helper must not follow an arbitrary game pointer. Its only allowed
write is the known saved-R13 word at`060c4be8`, and only when the fixed TCB,
saved SP, guard entry, saved PR, saved R14 and RTC-pointer identities agree.
Do not require saved R9 to equal the original submitter: the diagnostic build
legitimately rebinds it to the borrowed630 stub.

An entry cookie must arm only when the original old/current predicate accepts
and both complete old-word/current-byte values are valid BCD seconds. Success
at exit must revalidate the same identity and unchanged old word before
rebasing. The cookie can pack the old byte and entry byte because the entry gate
has already rejected nonzero high bits in the old word. An invalid cookie, failed
read, changed frame, invalid exit time or pre-existing rejection must leave the
saved context unchanged.

The synchronous call chain above is why the same suspended frame should not
leave and return to an identical state during one read. Still retain the exit
checks: they turn that assumption into an explicit runtime gate rather than a
silent write through stale state. Record accepted/rejected compensation so the
next execution distinguishes a successful loading adaptation from a guard that
simply did not run.

## Compiled integration review

The first adaptation build passed the read-only integration review recorded in
`integration_review.json` (13 checked facts). In the emitted SH-2 program,
`read_file` calls begin at `06001342` before ISO lookup at `0600134e`. The cookie
is retained in callee-saved R12. After the payload read and its FNV calculation
succeed, the end call at `06001408` receives that same cookie and status zero.
Directory, destination-capacity and transfer failures terminate before this
call. The original rejection instructions and diagnostic redirection remain.

This build's resident end is `06003ce8`, leaving 24 bytes before the private
window at `06003d00`. Its compact report is version 3, 208 bytes. Before a
terminal trap, `trap_r0` counts accepted observation-boundary writes, including
writes that happen to retain the same numeric seconds value. A terminal trap
replaces that field with the trapped R0, so the count must not be interpreted
after such a stop. These are static integration findings, not a claim that the
adapted game has completed a native run.

## CD paths outside that boundary

The original table adapters load `PROGRAM.BIN` slices through
`load_table` → `twc_cd_find_root` → `twc_cd_read_at`, bypassing `read_file`.
Their source references and already captured reports are recorded in
`cd_boundary_coverage.json`.

CAPA reads 32 KiB. The initial path creates guard process 13 at `06005786` and
then calls CAPA at `06005796`, without yielding. The intervening original
routine `0603de52` only calls leaf `0605b0ec`, which stores three GBR words and
returns. The process creator marks the different guard process as new (`00a0`)
and returns. Consequently this initial CAPA read follows guard allocation but
precedes its first RTC sample; no old-seconds baseline yet exists to rebase.

ACCT reads 224 KiB and has a later call at `06006dd4`. Run05 and run07 each show
one completed table read, CAPA. Run08 shows two completed table reads, with ACCT
last and its expected FNV `38d4533c`. Thus an actual later blocking CD path is
outside the first adaptation. Neither the time it consumed nor a claim that it
alone caused the observed rejection is established by these reports. If the new
run rejects again after ACCT, inspect this uncovered boundary before judging
the reviewed file-reader adaptation ineffective. No table-adapter change was
made during this review.
