# Actual player-close boundary: service688, selector20

Run25 reached the original player1 duration-close call after the observed match
and post-match scenes. It stopped deliberately at the unsupported selector20.
The closure has **not executed**. This folder contains a read-only source
contract, a model and reproducible evidence for that next dependency; it adds
no resident code, ROM patch, emulator operation or physical backup write.

`runtime_run25_close_contract.json` passes **31/31** integrity, source and
boundary checks. `verification.json` records **90/90 host checks**, covering 16
closure cases and nine independent executions of the audited BIOS addition
helper. Those host results are distinct from native execution.

## Observed state and required immediate effect

The frozen executed disc is SHA256
`145c51c51db1e7d8bbafcd4c1343e3f9ae6b9c517192bf6efc08799abdc07d49`.
Actual run25 MCA is
`c7215e9af9afead93fa6195fe8c569949abd19bb4d5876e664b961fbd39d49cd`.
All 9,180 initialized resident bytes still match kernel SHA256
`78ed6d24bf4f8175a36fb96a79da35c4a3dc293c82706bf1e703c36697445493`.
The run completed 103 file reads and 24,547 native ticks, then stopped with
report phase 255/error 0 at slot `06000688`, R4=`20`, call PC `06005d64`,
return PR `06005d68`. These are a controlled dependency boundary, not a
successful close or proof of a complete game flow.

The canonical counter at `060033f8` is 24,615 (`6027`). Player1's timestamp at
private `06003f30` is 7,710 (`1e1e`). Thus the source subtraction at this captured
boundary gives 16,905 (`4209`) native clock units. These are not guessed seconds
and are not a constant to inject into a later run.

| Field | Dense stats offset | Current RAM address | Before | Predicted immediately after20 |
| --- | ---: | --- | ---: | ---: |
| Maximum player duration |10 decimal (`0a`) |`060033b6` |0 |16905 |
| Minimum player duration |14 decimal (`0e`) |`060033ba` |0, unset |16905 |
| Accumulated player duration |18 decimal (`12`) |`060033be` |0 |16905 |
| Dirty publication byte |private+`53` |`06003d53` |0 |1 |
| Current backup error |backup+548 decimal |`060033d0` |0 |0 |

Stats base is `060033ac`, inside the existing 552-byte backup structure.
The three duration fields are at addresses congruent to 2 modulo 4. A native
implementation must use byte-wise big-endian access, or an equivalently safe
unaligned routine; ordinary SH-2 aligned 32-bit loads/stores are unsuitable.

The exact 32-byte stats record currently is:

```text
1a01000000000000000000000000000000000000000000000000000000000000
```

The model predicts:

```text
1a01000000000000000000004209000042090000420900000000000000000000
```

Scores remain the original initialized 512-byte block, SHA256
`16909b8f9308e00a50118d4179f7c4dab604e5b1417ca45053f72d874d663225`.
Player2 stamp, both player timestamps, session timestamp, selected slot,
statistics ID/start/continue counts, session-duration accumulator and global
elapsed total remain unchanged. Selector01 owns the separate session-duration
closure;20 must not perform it early.

## Source-derived algorithm

The supplied Japan ST-V BIOS is `epr-20091.ic8`, raw SHA256
`ac778ec04aaa4df296d30743536da3de31281f8ae5c94d7be433dcc84e25d85b`.
Swap the two bytes within each 16-bit word before interpreting CPU ROM offsets.
This contract audits ROM `3842..39d3`, especially20/21 at `392c..39a5`, the common
dirty tail at `39b6..39cb`, and addition helper`0ecc..0efa`. Exact span hashes
are in the boundary JSON and pinned by the verifier. No BIOS blob is included
in this folder.

For command 20 or 21:

1. Select player 0 or 1 from the command's low nibble; supported commands are
   restricted to the audited 20/21 pair in the native policy.
2. Read service 640's canonical clock **once**. Compute unsigned 32-bit
   `delta = now - timestamp[player]`, wrapping modulo2^32.
3. Read the selected record's accumulated player duration, add delta using
   the exact helper below, and write the result.
4. Replace its maximum only when `maximum < delta`, using unsigned comparison.
5. Replace its minimum when `minimum == 0` or `minimum > delta`, also unsigned.
6. Tail-call service 648, which sets the dirty byte to 1.

The BIOS selected-record sparse base is `20183d80 + 64 * selected_slot `.
Its sparse offsets`14`, `1c`, `24` correspond respectively to dense byte
offsets 10, 14, 18. The two player commands share the selected record; only their
starting timestamp differs. The native adapter's supported fresh profile is
slot 0. That restriction is explicit home-console policy, not an assertion
that the original BIOS supports only one slot.

The successful tail's literal at CPU ROM `39d0` names slot `06000648`.
The initial BIOS vector table at CPU ROM `c48` supplies resident `06001190`;
its body comes from ROM `30590..30597`. That body writes 1 to original
`06000653`, corresponding to private `06003d53`. A following native tick may
publish private state and clear this byte; dirty 1 is the immediate service
postcondition, not a guaranteed later-capture value.

### Exact overflow behavior

The helper first distinguishes the sign bit of the old accumulator. Its
semantics for all 32-bit inputs are:

```python
result = (old + delta) & 0xffffffff
if (old & 0x80000000) and not (result & 0x80000000):
    result = 0xffffffff
```

This is not generic unsigned saturating addition. For example,
`fffffff0 + 20` produces `ffffffff`, but `70000000 + 90000001` produces `00000001`.
The limited source interpreter in `contract.py` independently executes only
the seven opcode forms reached by this helper, including the RTS delay slot;
it does not emulate the complete BIOS or game.

No elapsed-time clamp, monotonicity rule or idempotence rule appears in this
path. The timestamp is not advanced after closing. A repeated close therefore
adds the same interval again. A zero duration can write a zero minimum, which
continues to have the source's unset-sentinel behavior. Preserve these exact
semantics rather than adding inferred bookkeeping rules.

## Error handling and ABI for later integration

The existing native contract validates private selected slot+`50` first.
Invalid slot reports `63c1` in the current backup error, changes no statistics,
timestamps or dirty byte, and must stop visibly. Valid slot clears the error
before dispatch. The canonical full model reports `6881` for unsupported
selectors; the currently resident begin-only implementation instead transfers
unsupported commands to the existing controlled trap with original R4/PR/SP
preserved. A later adapter must retain an explicit error/stop path; a zero
backup error at a controlled unsupported trap is not a successful return.

Normal SH C ABI applies: preserve R8–R14, PR and stack, and do not corrupt GBR
or the caller's interrupt state. Original call `06005d64` uses a delay-slot
`MOV #20,R4`. Its next instructions load and call `06006df2`, without inspecting
an R0/T result from 688. The native success status 0 is an adapter convention.
Serialization against input/credit/statistics updates must remain consistent
with the existing backup contract; no concurrent record writer is introduced
by this read-only model.

The current build does not link the optional start-statistics increment.
Its input diagnostics correctly record one accepted START while the selected
stats start counter remains 0. Closing 20 must not backfill that field from the
cumulative diagnostics or silently claim full arcade accounting.

## Reproduce without changing the game

From the workspace root:

```bash
python3 native_cd_r03/boot_analysis/native_backup/timing_close_contract/verify_close_boundary.py \
  /tmp/tecmo_port_artifacts/input_order_evidence/run25 \
  --output /tmp/twc-run25-close.json

python3 native_cd_r03/boot_analysis/native_backup/timing_close_contract/test_contract.py \
  --output /tmp/twc-close-contract-tests.json
```

Use `--build-dir`, `--bios` and `--epr` for a restored local checkpoint. The
verifier requires the frozen matching manifest, kernel, disc and actual MCA;
it hashes restored local artifacts instead of following old absolute receipt
paths. It deliberately requires this observed run25 boundary and values.
The host test supports `--cc`; its temporary shared object is deleted on exit.
Neither command starts an emulator or modifies any input artifact.

`negative_run24_close_contract.json` is an expected-failure control using the
earlier intact run24_video checkpoint. It retains all generic integrity checks
but rejects the absent selector20 stop and its different clock/delta. This
demonstrates that an earlier healthy game state is not mislabeled as the
observed closing boundary.
