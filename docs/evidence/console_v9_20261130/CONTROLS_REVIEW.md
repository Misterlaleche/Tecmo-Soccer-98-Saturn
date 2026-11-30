# M: control acceptance, one player

Frozen BIN: `1b2beab775605147d1bc5f59034cb6f059aaddcf714a0339cfc5f9ffa6d725e8`. The existing independent `identity_m_controls.json` passes all six endpoints and their ancestors. The repo verifier was run unchanged.

| Case | Evidence | Result |
|---|---|---|
| Start pauses the match | `m_match` → `m_pause` | One pause, active player retained, clock gate 1, native input/VBlank continue. |
| Pause is real | `m_pause` → `m_pause_hold` | 594 native frames and pad samples advance; game clock stays 3912, main iterations 2061, timer 90; actor and task-table hashes, CD status and sound control commands stay identical. |
| Start resumes | `m_pause_hold` → `m_resume` | One resume, clock +120, main iterations +118, gate 0; pause map is removed. |
| Menu return | `m_pause_hold` → `m_return` | Down selects RETURN TO TITLE; A returns once to original title; no BIOS exit, extra native start or menu/game reopening. |
| Held same-pad chord | `m_resume` → `m_chord_title` | A+B+C+Start returns once; holding all four does not cascade to BIOS. Complete release clears latch. |
| Held-title observation | `m_resume` → `m_chord_trace` | 307 asynchronous read-only samples observe original title while chord is held across native frames 4836–5075 (span 239). Exact transition frame is not claimed. |

## Visual review

The pause screenshot shows PAUSED, selected gold RESUME and white RETURN TO TITLE. The return video at requested 0.85 seconds shows selection moved to gold RETURN TO TITLE. On resume the menu disappears and the gold/orange P2 Press Start prompt remains visible on the field. Both return endpoints show clean title artwork, without the P2 prompt. At requested video seek 3.25 seconds, the chord-return video explicitly shows PRESS START BUTTON, confirming the original title rather than the New Game overlay.

Frame and video hashes, source paths, native report hashes and observations are recorded in `m_controls_visual_review.json`. The corresponding six native check reports are in this directory.

## Scope

This establishes emulator control-state and sampled visual behavior for frozen M. The captures used no audible output, so stable sound commands and zero sound errors are not an audible-music claim. Physical Saturn/MODE testing remains unperformed. BIOS identity/visual acceptance is reviewed independently. Two-player acceptance will be appended as a separate report once its immutable chain audit is available. No production sources or MCA files were changed, and this review did not launch Mednafen.
