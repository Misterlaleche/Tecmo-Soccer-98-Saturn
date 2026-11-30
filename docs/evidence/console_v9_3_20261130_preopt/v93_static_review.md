# v9.3 independent static review

**Superseded release status. Y and Z are rejected.** Their complete PCM runs exposed a tempo defect missed below. The corrected candidates are AA and AB. See the dated addendum before using these results.

Baseline 9a8dff70b715078eaa53ea00bcfd41a218bba742. Reviewed staged and unstaged production changes, tests, build and generated evidence. No implementation edits, rebuild, emulator or git mutations. Approved for the two reviewed profiles at source and frozen-disc-content level.

## Findings

- Critical — none identified.
- Important — none identified in the frozen profiles.
- Minor — common/twc_fnv.h silently selects little endian when all three compiler endian macros are undefined, because undefined identifiers in a preprocessor expression evaluate to zero. The pinned SH compiler supplies these macros, and this is not a defect in either frozen image. For a future compiler port, add an explicit defined check before comparing values.
- Minor — console/tests/test_audio_reuse.c describes the fingerprint and FNV as never permitting an incorrect prefix. FNV32 can collide, and appending the fixed two-byte trailer to a colliding prefix also collides. The second physical memory pass still detects intervening corruption and failed tail writes. Describe the guarantee as checking the complete prefix and detecting the tested corruptions. No change to the acceptance algorithm suggested for this release.

## Evidence

- Both raw game.bin hashes independently matched the supplied frozen hashes. Y d71a25d8aee6f5a577845665b087d97953122444f4a2b35a12280ef17da2c5ba. Z fab1e1a08997ddf991d857dcbaeabee322e86d19367165963b3987739ff26dcb.
- Read both frozen ISO9660 roots independently. SE_05.SEQ matched the transform of the authentic catalog source byte for byte. The original SG_DRV.DAT hash matched. PROGRAM includes both 2758 extent replacements, b0910009 at 06006b3e and the exact 24-byte veneer with the two expected literal targets at 06006c64.
- The native 68K instructions at 4fb8–4fd0 implement references relative to the track beginning. At 4fd4–4ff2 they accumulate the loop delta and remember the address after the first marker. At 5098–50a8 the track starts with a cleared loop pointer. The distinct tempo sequence pointer at 50c2–50cc and 50de–5106 supports retaining the original tempo header. The transform rebases all 199 physical references and validates two periods of 3389 events with the original 192-tick tail. The branch veneer restores the original PR and stack before the cleanup tail jump. The surrounding caller immediately overwrites r0 after returning.
- The raw reader performs the ISO lookup and destination capacity check before considering a bank hit. The helper requires exact kind, caller, destination, size, terminated name, fingerprint and full-prefix FNV before writing precisely one halfword. It bypasses only the physical bank request. The common full-file FNV, completed-read counter and RTC exit remain. A prefix miss leaves sound RAM untouched and takes the existing physical read path. No changes to the SG driver read or subsequent SE_06.SEQ read.
- The word FNV uses byte reads at the head and tail, aligned 32-bit volatile loads in the middle, and consumes each word in memory-byte order. Boot calls follow the runtime copy. Y's map places the helper at 002f6bfc, whole-file FNV at 002f6cf8 and relocated reset at 002f6da4, before the runtime limit 002f7000. Build/prepare flags, linker bounds, exact-source SHA/preimage checks, packed/raw reports and test coverage are coherent.
- The project owner reported 44 host groups passing and 189 of 196 broader tests passing. All seven errors require missing prototype fixture files. Those counts are attributed, not independently rerun.

## Outside approval

Actual scene duration, PCM continuity, muting at natural and Start exits, title reset, visual transitions and pause/P2 controls require the runtime evidence from the owning agent. Real Saturn, CD/MODE and SAROO hardware and listening quality are untested in this review. The frozen mastering CUE names game.bin; the final renamed release package must name TecmoWorldCup98.bin in its CUE FILE directive. The final delivery archives and release documentation were outside this source review.

## Addendum, 2026-11-30 — correction of the tempo review

The original review inferred that an unchanged tempo table header correctly repeats the original tempo. That conclusion was wrong. I checked the pointer traversal but missed the state of the separate 68K countdown. Event ticks alone cannot establish that later passes take the same real time. The project’s full PCM measurement uncovered the discrepancy. The original Y/Z findings remain here for provenance. Neither Y nor Z is approved for release.

I checked the corrected source against SG_DRV Ver1.30 instructions. The initial tempo fetch starts at song+8 regardless of the loop pointer. At 4778–4780 the driver subtracts the current fixed-point advance from an unsigned 32-bit remaining duration and fetches only on borrow. At 47ca–47cc it adds duration shifted left by eight to that already wrapped accumulator. At 47d0–47e8 the two integer divisions derive the new advance. The tempo table cursor at 50de–5106 returns to the header-designated entry when it reaches the event table. Returning to the zero-duration entry left the wrapped value in place and changed the advance from 59 to 49.

An independent calculation on the extracted bytes jumped directly from borrow to borrow. At poll 1 both sequences have advance 59 and countdown 0x001ab7cf. At poll 29679 the old Y has advance 49 and countdown 0xfffffff5; corrected AA has advance 59 and countdown 0x001ab7f5. At polls 59358 and 89037 the corrected calculation re-enters the duration-6840, tempo-410958 entry and retains advance 59. This is a static prediction from the driver semantics. The observed runtime evidence must come from separate captures.

The complete Y and AA on-disc sequence files differ in exactly one byte, offset 0x3f, changing the word at 0x3e from 0008 to 0010. No note, gate, event-loop marker, first-pass tempo entry or tempo value changes. The production validator now guards the only mutable header field, positive repeat duration, exact authentic source, and original tempo-table content. The test code separately models the native unsigned carry path and checks guarded driver opcodes. Both prior minor findings were addressed in source.

The new profile-parameterized reviewer passed 31 of 31 checks for **AA (CD_MODE)** and **AB (SAROO)**, including the target flags, actual BIN sectors, ISO sequence and driver hashes, corrected tempo header, extents and linked exit veneer. Both contain sequence SHA256 05377dd70972ba04f1ccf1147b859b83bb300a8a3118d43f3dd8e0ae8105c84d. The same reviewer run against genuine Z, with its own correct BIN and sequence hashes, fails specifically on the tempo target. JSON records are linked_AA.json, linked_AB.json and linked_Z_negative.json alongside this review. The earlier Y-specific script and report are preserved. The additional reviewer is ../analysis_demo/review_linked_demo_profile.py.

**Decision:** approve AA/AB for the reviewed static tempo correction and linked-image content. No outstanding critical, important or minor static findings in the correction. Release remains conditional on runtime verification of repeat timing, PCM continuity and scene exits on the final candidates. This review did not listen, run an emulator, rebuild, or test physical hardware.
