# v8 console flow: original-code audit

## Scope and source

Read-only investigation of `/tmp/tecmo-title-select-worktree`, based on v7 commit
`9f5922fdeb747fc736260fb351a4c00cffa9e6dd`. No production file was edited and no
emulator was launched by this investigation. Disassembly is derived from the
verified EPR, not from a presumed game revision.

- EPR: `intake_r02/recovered/epr20819.24`, 1,048,576 bytes.
- SHA-256: `01fffeb510af9b3d37ff0c702f91f12562096a091a81e8afe1cef30f5dec7f2c`.
- All addresses below are SH-2 runtime addresses. Subtract `0x06000000` for EPR
  offsets. End addresses are exclusive.
- The resident kernel has only 12 bytes of unallocated room in v7. The following
  recommendations do not assume that its ABI/window can be expanded.
- Auxiliary evidence is a **previously recorded** v7 title state. Reading it
  does not validate new code. See `title_state_static.json`.

## Main finding

The original font and VDP2 text-plane functions can implement the console UI.
Keep the title's original task 0 rendering its background and run a yielding
menu inside the title's existing task 1. Opening the menu must not execute the
original credit-consuming START transaction. Only **New Game** should invoke
the new console start transaction, set `selected_players`, and return success
to the original title routine.

An accepted START on Tecmo, an attract demo, or a ranking page must first let
that scene perform its existing cleanup. Then route the coordinator to the
original title function and auto-open the menu. Loading the title directly from
inside the demo's input poll would leave its tasks and resources alive.

## Original scene coordinator and title

The coordinator entry is `0x0600577a`. Its ordinary loop calls:

| Call instruction | Target | Role |
| --- | --- | --- |
| `0x0600582c` | `0x06006c64` | Region-dependent credit/statistics page |
| `0x06005832` | `0x06006b58` | Tecmo logo, scene byte 0 |
| `0x0600583e` | `0x06006bcc` | Title, scene byte 1 |
| `0x0600584a` | `0x060069e0` | Scripted attract sequence, scene byte 3 |
| `0x06005856` | `0x06006b58` | Tecmo logo again |
| `0x06005862` | `0x06006bcc` | Title again |
| `0x0600586e` | `0x060068cc` | Match demonstration, scene byte 4 |
| `0x0600587a` | `0x06052da0` | Three ranking/record pages |

The current scene is byte `0x060792a5`. The coordinator calls the session
controller `0x06005a88` at `0x06005884` if a scene returns 1. Session entry writes
scene byte 5 and initializes the original game state before team selection.

### Title function `0x06006bcc`

1. Writes scene byte 1.
2. Initializes video through `0x0603c7e0(8)`.
3. Loads title resources through `0x060051d4`.
4. Fades in using `0x0600a0e0(15)`.
5. Calls the common idle poll, then `0x06005634(1)` to yield.
6. Times out after 300 loop iterations; the local timer is R14 and the limit is
   the u16 literal `0x06006c30 = 0x012c`.
7. On acceptance or timeout, fades out and calls `0x0600526a`, which removes the
   title's task 0, then returns 1 or 0.

The title poll call begins at `0x06006bf8`, original bytes
`d315430b0009600e88018b01a0066cd3`. Its literal `0x06006c50` contains
`0x06008a9e`. **That literal is shared with the Tecmo loop**, so replacing it is
not a title-only hook.

A blocking menu loop that repeatedly calls `0x06005634(1)` from inside this
poll leaves the title's outer R14 timeout unchanged while the menu is open. The
title background task keeps rendering normally. A START that opens the menu
must be released before it can confirm New Game, or an explicit edge must be
consumed, so that one physical press cannot immediately perform both actions.

### Common poll `0x06008a9e`

The only live absolute literals pointing to this function are:

| Literal | Call context |
| --- | --- |
| `0x060069d8` | Match demonstration |
| `0x06006b0c` | Scripted attract sequence |
| `0x06006c50` | Tecmo and title |
| `0x06052e9c` | Three ranking/record pages |

Replacing these four literals with a resident scene-aware console poll is an
alternative to patching the poll's prologue. It must retain the normal prompt
and per-frame behavior required by the caller, while removing credit gating.

Original poll behavior:

- Processes the queue at `0x06079304` through service slot `0x0600066c`.
- Uses published credit/status bytes based at `0x060764dc`.
- Draws the prompt through `0x06008daa` and credits through the functions below.
- Tests P1/P2 fresh-pressed u16 words `0x06077f6c` / `0x06077f6e` with mask
  `0x0800` for START.
- Invokes the service pointer in slot `0x06000664` with R4 = player index 0/1.
- On result 1, writes u16 `0x06097148 = 1` for P1 or 2 for P2, then returns 1.

The build relocates original ST-V services to its private window; implementation
must use the generated relocation/symbol map rather than calling an unpatched
BIOS slot. In the current layout original slot `0x06000664` maps to
`0x06003d64`. Verify against the build manifest at integration time.

`0x06008ba0` handles player joins, `0x06008cba` handles continuation, and
`0x06008d8e` dispatches credit-only drawing. These are separate from the idle
poll and still need the console-native credit policy and renderer stubs.

### Safe New Game transaction

Keep `selected_players` unchanged while opening New Game/Options. On New Game:

1. Call the console version of the native start service for the chosen player.
   This must accept without requiring/decrementing a credit, but preserve
   private timing/session initialization and accounting invariants.
2. After successful return 1, write u16 `0x06097148 = 1 << player_index`.
3. Return 1 from the title poll. The original title closes its task/background.
4. Let the original coordinator/session startup run.

The original start service also initializes private clock words and sets the
game-active slot byte. Merely setting `selected_players` and bypassing that
service loses these side effects. Conversely, performing this transaction when
Options opens falsely begins a session. For a P1-only initial console menu, use
player index 0 consistently. P2 join can continue through the original join
path under the new coin-free service policy.

## Concrete post-attract dispatcher hook

The 16-byte coordinator block `0x06005884..0x06005894` is a useful hook that
preserves scene cleanup and the existing game-close branching.

Original bytes:

```
b10000096403604e880189f3af890009
```

Original meaning: call `0x06005a88`; if `(signed char)R0 == 1`, branch to
`0x06005878`, otherwise branch to `0x060057a6`.

The only external static direct branches to this block are the six acceptance
branches at `0x0600583a`, `5846`, `5852`, `585e`, `586a`, `5876`, all targeting
**the block start**, `5884`. No live literal or branch to its interior was
found. The last ranking page falls into the block after its own success test.

Suggested 16-byte replacement, with a resident HWRAM thunk address in the last
word:

```
06005884: d302   mov.l @(0x06005890,pc),r3
06005886: 430b   jsr @r3
06005888: 0009   nop
0600588a: 402b   jmp @r0
0600588c: 0009   nop
0600588e: 0009   nop
06005890: <32-bit thunk address>
```

The thunk returns a continuation PC, not a boolean. Pseudocode:

```c
uint32_t console_dispatch(void) {
    if (*(volatile uint8_t *)0x060792a5 != 1) {
        auto_open_title_menu = 1;
        if (((int (*)(void))0x06006bcc)() != 1)
            return 0x060057a6; /* menu cancelled / title timed out */
    }
    int result = ((int (*)(void))0x06005a88)();
    return (signed char)result == 1 ? 0x06005878 : 0x060057a6;
}
```

The thunk, `auto_open_title_menu` flag, and all code that remains on the return
path through `0x06005a88` **must remain resident in HWRAM**. A game load will
overwrite a transient LWRAM menu. Do not call the whole game controller from a
transient UI function and expect to return to its code later.

This hook avoids a direct BSR from `5884` to the proposed credit-code cave: the
distance to `8e88` exceeds the SH-2 BSR range. It also avoids moving the
PC-relative instructions in the prologue of `0x06005a88`.

### Region-specific credit/statistics page

`0x06006c64` runs only if byte `0x0607652b == 4`; it waits for a change in credit
count or 300 ticks and does not call the common START poll. The captured v7 title
does not take this path. A console build should omit this obsolete page, for
example by removing its coordinator call at `0x0600582a..0x06005830`, after
asserting the original bytes. This is distinct from the user-facing attract
text scripts handled by the other investigation.

## Credit renderers: audited code reuse range

Candidate range: **`0x06008e88..0x060094cc`**, **1,604 bytes**.

Region SHA-256:
`528f7f9d55baf544441e857ce952e6c85c0709b1c8185892b16d847102f1fc06`.

| Entry | End | Original first 16 bytes |
| --- | --- | --- |
| `0x06008e88` | `0x0600902a` | `2fe6e601d5982fd62fc66c4c2fb62fa6` |
| `0x0600902a` | `0x06009270` | `e601d53d2fe62fd62fc62fb66c4cd730` |
| `0x06009270` | `0x060094cc` | `2fe6e601d5442fd62fc66c4c2fb62fa6` |

The range contains the three credit renderers and their private literal pools.
The next function at `0x060094cc` clears credit strips and resets redraw state;
it has nine live external literal references and **must be preserved** unless
separately replaced.

### External branch sites

All real references found are to the three entry points:

| Source | Instruction | Target |
| --- | --- | --- |
| `0x06008ae0` | `b3c6` BSR | `0x06009270` |
| `0x06008b22` | `b1b1` BSR | `0x06008e88` |
| `0x06008b30` | `b27b` BSR | `0x0600902a` |
| `0x06008bf8` | `b217` BSR | `0x0600902a` |
| `0x06008c1c` | `b205` BSR | `0x0600902a` |
| `0x06008c20` | `b132` BSR | `0x06008e88` |
| `0x06008c62` | `b111` BSR | `0x06008e88` |
| `0x06008c72` | `b1da` BSR | `0x0600902a` |
| `0x06008c98` | `b2ea` BSR | `0x06009270` |
| `0x06008ca0` | `b0f2` BSR | `0x06008e88` |
| `0x06008ca4` | `b1c1` BSR | `0x0600902a` |
| `0x06008cec` | `b0cc` BSR | `0x06008e88` |
| `0x06008d14` | `b189` BSR | `0x0600902a` |
| `0x06008d2e` | `b17c` BSR | `0x0600902a` |
| `0x06008d5c` | `b165` BSR | `0x0600902a` |
| `0x06008d60` | `b092` BSR | `0x06008e88` |
| `0x06008d9c` | `a268` BRA | `0x06009270` |
| `0x06008da0` | `b072` BSR | `0x06008e88` |
| `0x06008da6` | `a140` BRA | `0x0600902a` |

The two BRA tail calls restore PR in their delay slots. Do not turn those BRA
instructions into RTS in place: RTS latches its target before the delay-slot
PR restoration. Calling a preserved RTS/NOP entry stub keeps that behavior
correct.

Keeping `000b0009` (RTS/NOP) at all three entries leaves 1,592 reusable bytes in
three fragments: 414, 578, and 600 bytes. Alternatively, redirect all 19 call
sites to a single audited void stub, allowing the whole range to be laid out
contiguously. The callers do not consume the renderers' R0 result.

Audit false positives:

- Raw 16-bit BRA candidates at `819a`, `82de`, `82e2`, `851a`, `851e` are low
  halves of 32-bit function-address literals (`0605a670` or `0605a68e`). Their
  surrounding instructions use those literals as pointers; they are not code
  branches into this region.
- The sole apparent external PC-relative reference is word `9f58` at `8e86`.
  It is the low half of literal `06009f58` at `8e84`, used by the prompt eraser.
- No external conditional branch, MOVA, or actual PC-relative data load into
  the interior was found.
- Seven apparent 32-bit interior pointers occur only at EPR offsets `e31f8`,
  `e547c..e548c`, and `e5794`, beyond the original initialized region. Original
  startup clears `0x060764d0..0x06100000`; these are not live pointer tables.

These are static findings, not an exhaustive proof against every possible
computed pointer. Preserve the entry points or patch the identified callers,
assert the EPR hash and region preimage, and verify runtime paths afterwards.

## Text and clear ABI

### Original printer `0x0603e110`

```c
void print_text(const char *s /* R4 */, unsigned x_cell /* R5 */,
                unsigned y_cell /* R6 */);
```

- Uses the original font; no new raster assets or arbitrary overlay font are
  needed.
- Text map base: `0x25e7c000`.
- X and Y use **8-pixel text cells**, not the doubled logical coordinates used
  by some original wrappers. Actual physical appearance still follows the
  current video mode.
- Font mode byte: `0x060764fc`; the existing title capture has value 1.
- Proportional font descriptor table: `0x06070ad4`, 8 bytes per ASCII character
  from ASCII 32. High bit `0x8000` in the first u16 denotes a narrow 1-cell glyph;
  others are 2 cells wide. Glyphs are 2 cells tall. Lowercase has valid entries.
- Style/palette OR word: u16 `0x06096240`; existing title capture has value 0.
  Save/restore this word if temporarily changing it. A `>` cursor works with
  the established font palette and avoids assuming unverified color banks.
- The routine obtains string length then sign-extends an 8-bit length. Keep
  each string below 128 characters.
- It preserves the usual SH-2 callee-saved registers and PR. A normal C call
  with the project's ABI is suitable.

### Rectangle clear `0x06009f58`

```c
void clear_text(unsigned x_cell /* R4 */, unsigned y_cell /* R5 */,
                unsigned width /* R6 */, unsigned height /* R7 */);
```

Arguments are taken as unsigned 8-bit quantities. It clears the same map,
handles crossing X=64, uses 128 bytes per map row, and places the second
horizontal map plane at +`0x2000`. This is preferable to printing spaces with a
possibly mismatched proportional width.

The low-level cell writer `0x0603d000` has arguments map R4, X R5, Y R6, tile R7:

```
address = map + (x < 64 ? 2*x : 0x2000 + 2*(x-64)) + 128*y
```

Wrapper `0x06009f20` prints text after doubling X and Y. Wrapper `0x06009f3c`
erases a string footprint after doubling X and Y. Do not mix their coordinates
with direct calls to `3e110` / `9f58`.

### Prompt renderer `0x06008daa`

Arguments: R4 = status 0/1/2, R5 = layout selector 0/4/8. Blink phase comes from
`0x06076518 & 0x1f`. The position table is `0x06065105 + R5*2`; status selects
offset 0 (INSERT COIN), 2 (INSERT MORE), or 4 (PRESS START) for X, with Y at
offset 1. The erase call uses X from offset 4, width 34, height 2.

| String address | Original text | Pointer literal |
| --- | --- | --- |
| `0x060648f8` | `INSERT COIN(S)` | `0x06008e78` |
| `0x06064908` | `INSERT MORE COIN(S)` | `0x06008e7c` |
| `0x0606491c` | `PRESS START BUTTON` | `0x06008e80` |
| `0x06064930` | `CREDIT ` | `0x06009100`, `0x0600939c` |
| `0x06064938` | `CREDITS ` | `0x06009104`, `0x0600936c` |
| `0x0606495c` | `FREE PLAY` | Inside credit renderers |

Replacing only the CREDIT strings is insufficient: the renderers separately
print numbers, fractions, and FREE PLAY. Stub their entry points instead.

The font-table widths are: PRESS START = 21 cells, PRESS START BUTTON = 34,
New Game = 15, Options = 13. The original title prompt uses X=26/Y=40 in the
central layout. Menu placement should be visually checked with the original
title background once implemented.

## Justified transient LWRAM ownership

Use the consumed title-file staging buffer, not arbitrary zero-filled memory.

- `0x060051d4` reads TITLE_W/S into `0x00200000`, with original capacity argument
  `0x00060000`.
- It reads the header at `0x00200008`.
- `0x06009ce0` copies the palette blocks (count * 32 bytes) to CRAM
  `0x25f00000`.
- `0x06009d84` copies each 8-byte texture descriptor to `0x06078294` and pixel
  data to VDP1 VRAM starting at `0x25c08000`. Descriptors store dimensions and
  VDP1 addresses, not the source LWRAM pointer.
- It spawns task 0 at `0x0600528a`. This task draws from four fixed EPR templates
  `0x06064ed0`, `64ef0`, `64f10`, `64f30` and parameter tables `64f50..64f6e`,
  calling `0x0605d18c`. The latter uses the imported texture table through GBR;
  it does not refer back to the staging source.
- The prior title-state capture confirms task 0's retained registers point to
  those EPR tables; no LWRAM title-file pointer remains in its yield frame.
- Only tasks 0, 1, 12 (audio/script), and 13 (RTC monitor) are active in that
  capture. The normal task 12/13 loops do not consume this staging region.

**DMA caveat:** `0x0605d2a8` starts DMA and returns asynchronously. Before
overwriting the source, call original wait helper `0x0605d3cc`. The title's fade
already yields many frames before its first poll, but an explicit wait makes
the ownership handoff clear.

Example allocation while title is paused:

| Span | Purpose |
| --- | --- |
| `0x00200000..0x00210000` | Transient menu code/data, at most 64 KiB |
| `0x00210000..0x00216000` | Explicit 24 KiB BUP workspace |

All UI execution must return to resident code before any next scene/file load.
Reload UI on each title visit if its buffer may have been used by another
scene. Persistent settings and auto-menu flags need an explicitly owned
resident location or the intended backup service, not this transient range.

The original task 1 has only 1,024 bytes of stack:
`0x060c7800..0x060c7c00`; captured saved SP is `0x060c7bc8`. Avoid large automatic
buffers or library formatting there. If a larger private stack is introduced,
it must cooperate with `0x06005634`'s saved task-stack pointer and restore the
original stack before returning.

## Integration verification still required

Static analysis establishes patch points and memory lifetimes; it does not
prove the new UI. Verify a fresh boot, START from Tecmo and both attract types,
menu cancellation, Options returning to title, New Game and P2 join, all credit
render paths absent, and original post-match closure. Check the UI payload's
code/data/stack bounds and ensure that no return address points into LWRAM when
the original game begins loading its next scene.

See companion disassembly files and `credit_region_refs.json` for the raw
evidence. The resulting production patch should carry exact old-byte guards,
an explicit memory-map contract, and separate runtime evidence.
