# Original RTC guard and late whole-RAM wipe

## Finding

The original program contains a specific RTC observation guard that queues a
slave-CPU function to clear **both complete 1 MiB work-RAM banks**. The intact
70-second `run07` capture already contains a suspended guard comparison whose
captured operands select that destructive branch. This explains a concrete
route to the later corruption; it is not an ordinary overlap confined to the
new resident kernel.

No code was patched, state resumed or emulator launched in this investigation.
`diagnose.py` is a read-only input analysis tool. Its ten source checks passed;
`diagnosis.json` records exact source-range, state and image hashes.

## Exact original chain

Source: private verified `epr20819.24`, SHA-256
`01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c`.
RAM addresses below equal raw program offset plus `0x06000000`.

| Address | Established behavior |
| --- | --- |
| `0605d9cc..0605d9d6` | SGL initializes the pointer at `0605e128` to status buffer `0605e158`. |
| `06004124..06004136` | Game stores that status pointer plus four in `0607651c`: hence `0605e15c`. |
| `060628bc..060628d4` | Original INTBACK status handler copies OREG0, then seven consecutive RTC bytes from OREG1..7 to status-buffer offsets4..10. |
| `06005782..06005788` | Creates game coroutine/process ID `0x0d`, entry `06036b78`. |
| `06036b8a..06036bc8` | Reads byte6 through the RTC pointer, yields for23 scheduler ticks, then11 while unchanged. Compares old/current seconds high nibbles. |
| `06036bca..06036bce` | On the rejected transition, calls `0605a4f0` with R4 and R5 both `06036bd4`. |
| `0605a4f0..0605a502` | Writes SGL slave command `0x30`, function pointer R4, argument R5, advances the queue by12 and signals the other CPU. |
| `06062b9a..06062bae` | Slave consumes the command; table at `06062bec + 0x30` selects generic callback wrapper `06062c38`. |
| `06062c4a` | Wrapper calls the function pointer in R0, leaving PR=`06062c4e`. |
| `06036bd4..06036be8` | Callback clears `00200000..00300000`, then `06000000..06100000`, using helper `06009bfe` with length `00100000`. |
| `06009bfe..06009c26` | Seeds zero at the destination, selects DMA mode index`0x11`, invokes `0605d32c`, then waits via `0605d3cc`. |
| `0605d3a0 + 17*2` | Mode-table value`0x4a01`: longword fill, fixed source and incrementing destination. One MiB becomes `0x40000` transfers. |

The checked byte is `0605e162`, the RTC seconds byte. The captured surrounding
record has the recognizable year/month/day/hour/minute/second form; the source
copy establishes where it came from. This guard does not use our service`0x640`
private clock counter. Its purpose should not be overstated as a proven copy
protection check: what is established is the RTC predicate and its RAM-clear
consequence.

For valid BCD seconds, the source accepts a changed byte when its high nibble
matches the previous high nibble, or advances by`0x10`, with`0x50` wrapping to
zero. It does not require a one-second increment, and it does not detect every
backward change within the same decade.

```text
if current == previous: yield again
else if tens(current) == tens(previous): accept
else if tens(current) == next_decade(tens(previous), wrap=0x50): accept
else: enqueue clear_both_work_RAM_banks
```

`diagnose.py` preserves the original signed-byte operations rather than assuming
all possible inputs are valid BCD.

## Captured evidence

The process table begins at`06078038`, stride16, so process`0x0d` is at`06078108`.
Its saved SP is the long at offset4. The yield routine `06005634` saves PR,
R14,R13,R12,R11,R10,R9,R8 in that order starting at the saved SP; consequently
the old seconds are saved R13 at SP+8.

| Capture | Saved guard frame | Current RTC seconds | Predicate from those captured operands |
| --- | --- | --- | --- |
| run05,50.318s wall capture | SP=`060c4be0`, PR=`06036b9a`, R13=`48` | `51` | Accepts next decade`40→50`. |
| run07,70.582s wall capture | Same SP/PR, R13=`31`; wait counter3 | `54` | Rejects`30→50`; allowed next decade is`40`. |
| run06,100.104s wall capture | Process table/stack already corrupted | Not a valid RTC record | Do not decode corrupted bytes as a genuine guard frame. |

In both intact frames R14=`0607651c`, R12=`06005634`, R10=`50`,
R9=`0605a4f0`, matching the source. All three runs report the same input images:

- BIN SHA-256 `2c4d5af306dd7cc3e97474944531c2d7d2cd2473df8ad6185f70fe2ff8fe62b0`.
- ISO SHA-256 `4843b8ee536faeb82ded905360d0ad45a9898982bc010ac625b5084ed45fff68`.
- CUE SHA-256 `a963ecf449a707428122f1b2d06917b37334f1f523c2512b2da5b508b61424c8`.

The independent hardware audit found run06 slave DMA0 registers:
SAR=`06000000`, DAR=`06100000`, TCR=`0`, CHCR=`4a03`, DMAOR=`09`, with
R4=R5=`06000000`, R6=`00040000` and PR=`06062c4e`. These match the second
complete-bank fill. Subsequent repeated saved SR/PC words explain why the final
RAM contains `000003f1/00000002` patterns instead of remaining all zero.
See sibling `native_backup/runtime_capture_comparison.json` for its independent
memory/DMA inspection when included in the checkpoint.

The master PR=`0605edde` is a downstream symptom. Original `0605edd8` loads the
synchronization callback from GBR+`0x3c8`, then calls it at`0605edda`. Original
initialization binds that callback to `0605e9f0`, an RTS/NOP leaf. Its zeroed
callback cell after the wipe does not establish that the callback caused it.

## Cause boundary and next minimal test

The intact run07 state proves a **pending failing comparison**. This analysis
does not execute its continuation. The separate run06 state proves completed
whole-bank DMA consistent with the exact original callback; its first violating
RTC transition was not captured before destruction.

The strongest causal candidate is a timing assumption broken by synchronous CD
loads: RTC status continues to advance while the cooperative game coroutine is
suspended, so successive observations can skip more than one ten-second
boundary. Run07 has progressed through several resource reads and still retains
old seconds`31` against current`54`. The two byte values alone do not prove the
exact elapsed interval or isolate CD from every other source of scheduling delay.
The retained retail BIOS, native credit-clock counter and controller reset
combination have not been shown to be the cause of this branch.

Before changing behavior, the minimal next experiment is one bounded trace at
`06036b9a..06036bca`, recording old/current RTC bytes, process wait state and
current file operation immediately before the rejected branch. Record RTC and
frame counters at CD-call entry/exit, and the queued callback at`0605a4f0`.
Stop at that branch so the registers and game state survive. This will isolate
the blocking interval without suppressing the guard or permitting the wipe.

The last stable capture is useful original-code progress, not evidence of
long-term stability, complete gameplay, audio output or physical MODE hardware.

## Reproduce the analysis

```sh
python native_cd_r03/boot_analysis/rtc_guard/diagnose.py
```

The exact private EPR and the matching `.mca` captures are external inputs.
`--epr`, `--evidence`, `--disassembler` and `--out` can override their locations.
With the existing analysis-only SH2 disassembler, the command also emits the
bounded original disassembly. It does not write any program, BIOS or disc bytes.
