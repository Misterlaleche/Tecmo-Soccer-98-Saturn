# Supplement: final transition report and visible kickoff

Independent read-only review, 2026-11-29. Earlier review reports and their
manifests remain unchanged.

The final combined transition analyzer was rerun with its Right-acceptance
link. All **58 checks pass**, and `combined_final_reverified.json` equals
`combined_final_verified.json` in full. The measured transition remains
972 → 794 observed native periods, with 948 commands, 764 sectors, 46 batches,
and the same eleven ordered requested resources.

The actual `combined_field_video/frame.png` was inspected visually. It shows
**JPN–USA, 0–0, TIME 90, center-circle kickoff, the player 1 marker, and CREDIT
0**. Its SHA-256,
`137cb48169fe177678514d1021954a9338d2efc02c746f80c68705293160fd7d`,
matches the finalized capture receipt.

Recomputing the diagnostic from the two actual MCA files reproduces
`combined_field_video_diagnostic.json` exactly. Over the direct continuation:

- Native frames advance 5,055 → 5,174: **119 periods**.
- Native samples and the original main loop each advance **119**.
- Busy samples remain zero; no new CD read calls, commands, sectors, batches,
  or completed file reads occur.
- The captured kernel, input, and CD error fields remain zero.
- Human actor **10**, port **0**, retains possession at the original kickoff
  wait, saved PR `0x0601c950`. Its wait counter advances **122 → 241**, below
  the original 300 limit. The live kickoff code matches the verified EPR.

The exact ancestry is:
`combined_confirm_a1` → `combined_match20` → `combined_match_intro10` →
`combined_match_video` → `combined_field_load15` → `combined_field_video`.
All links match the actual state hashes and successful receipts for the same
combined BIN. The clock counter advances 120 over the final pair; this distinct
counter is not substituted for the 119 native-frame observation.

The separate A-delivery-layer branch was spot-checked against its actual
observer log and metadata. Recorded native, private, pending, game-press and
confirmation events match their source rows; the game A press precedes the
positive-countdown postconfirmation wait. The source/receipt identities and
the separate 18-check confirmation report agree, and P2 stays neutral with no
new CD calls or commands. That branch begins at the same Right state but is
kept distinct from the A1-to-field chain. Its 18-check report was identity
checked here; the main A1 report had already been independently rerun.

`field_smoke_verification.json` records **34 passing checks** covering these
state, source, image, lineage and input-layer observations. No emulator or SDK
build was launched by this reviewer.

This closes the requested visible-match smoke at kickoff with advancing game
loops. It does not establish a new in-match action, all controls, a complete
match, or physical Saturn timing. No substantive mismatch was found in the
reviewed evidence. Package identity and member verification remain separate.
