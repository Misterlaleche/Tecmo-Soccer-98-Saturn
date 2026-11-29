# Integration ledger — transient boot and full 688

Specification: parent approval following private checkpoint of image
`145c51c5…07d49` and public commit `1499077`.

The existing reviewed prototype is the plan. Only the temporary boot-body
layout and complete timing service are promoted. START/report v4 remain;
the A/B/C prototype is excluded. Parent owns publication and emulator runs.

## Gates

1. Option validation before mutation; incompatible timing profiles rejected.
2. Old default and old full-profile timing-begin links remain identical.
3. One ELF for the transient profile, explicit section exports, limits and
   exact complete TRANSFER verification.
4. Full service uses the existing verified native backup implementation and
   restores original command/caller on its unsupported-command trap path.
5. Actual disc build and independent read-only review; no emulator run here.

Ruling: continue in the explicitly assigned source directory and leave Git
operations to the parent — this is the existing team ownership contract, and
the prior live image is preserved independently before mutation.

Ruling: full timing requires native backup, but does not intrinsically require
transient boot — a smaller valid legacy layout may fit; every link must still
pass the unchanged resident reservation ASSERT.

Task 1: profile tests written before parser changes; RED run pending.

Task 1: complete — 10 option tests failed before parser extraction and now pass.
Task 2: complete — 7 real-ELF export/mutation tests failed before layout checking and now pass.
Task 3: complete — isolated default and former timing-begin kernels are byte-identical; oversized legacy full profile fails the resident ASSERT.
Task 4: complete — final disc built with no diagnostics; 9 disc checks and 15 integration checks pass. Kernel/TRANSFER exactly match the reviewed combined prototype.
Task 5: complete — final independent live-build review passes26/26 in
`../../../boot_analysis/rtc_guard/transient_full_integration_review.json`.
The separate linked-wrapper model passes128 cases in
`../../../boot_analysis/rtc_guard/timing_full_wrapper_integrated_review.json`.
The reviewer inspected the actual ISO/BIN and regenerated loader arguments,
exports, checksums and patches. Root owns fresh run26; executables and manifest
remain frozen. No emulator was run by this implementation task.
