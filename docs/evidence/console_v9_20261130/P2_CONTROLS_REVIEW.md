# M: two-player control acceptance

Frozen BIN: `1b2beab775605147d1bc5f59034cb6f059aaddcf714a0339cfc5f9ffa6d725e8`. `identity_m_p2.json` independently passes the complete19-run chain. The unchanged repo control verifier passes all relevant cases.

| Action | Native outcome | Visual outcome |
|---|---|---|
| P2 Start during the P1 match | One additional native start transaction, player mask1→3, no pause, no coins or credits. | TEAM SELECT shows Brazil/Argentina and 1P/2P markers. |
| P1 Start during the join selector | Pause/resume/return/BIOS counters stay0, gate remains0, selector task2 stays live at060085e6 while the stale match flag is1. Native frames/pads/main loop continue and selector timer19→16. | TEAM SELECT remains visible with no pause menu. |
| Both teams confirm | Mask3 and a live native match controller at0600d114; two native start transactions, no coins or credits. | Both teams have returned directly to the field. |
| P2 Start pauses, then P1 Start resumes | One pause and one resume, mask3 preserved; resume advances clock/main by120. | Pause menu appears over the field, then disappears. |
| P1 Start pauses, then P2 Start resumes | One further pause and resume; clock/main advance111, no return or BIOS exit. | Match field remains restored. |

The selector regression is separately checked in `m_selector_start_guard.json` from immutable verifier snapshots. The standard pause guard is therefore tested against the actual join-selector condition that retained `match_active=1`, not merely against a synthetic flag. The tested guard recognizes a live match controller, which differs from the selector controller.

The native start accounting after P2 join is `[2,0]` in this original free-play flow. Acceptance checks the total transaction count and the independently recorded P2 input, not a false assumption that the service ledger is indexed one-to-one by physical pad. The test confirms both-player configuration and Start behavior; no directional-motion claim is made.

All frame/video/report hashes are in `m_p2_controls_visual_review.json`. Audio output is reviewed separately, and no physical Saturn/MODE acceptance is claimed. This review launched no emulator and changed no production sources, receipts or MCA files.
