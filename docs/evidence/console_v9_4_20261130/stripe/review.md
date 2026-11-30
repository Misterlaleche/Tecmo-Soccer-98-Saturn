# Startup source review

## Early Jo errors can block behind a black display

The new derivation changes the display request before `jo_fs_init` to off. This reproduces the one-variable diagnostic change on the successful boot path. The launcher's SDK configuration enables `JO_DEBUG` and `JO_COMPILE_WITH_PRINTF_SUPPORT`. If `jo_fs_init` exhausts its retries, `fs.c` calls `jo_core_error("Fail to read the CD")`. `core.c` renders the error and calls `jo_core_suspend`, which waits for START. Neither the handler nor the wait requests DISP on. Control has yet to reach the application's completed LOADING and visible error reporter. The prior early display-on therefore provided a visible explanation and prompt on this failure path, while the current derivation can wait on a black screen. Publish a completed error screen on this path and restore the prior hidden state if initialization resumes.

## Post-build verification does not bind the linked core to the checked source

`prepare_boot_core.py --verify-only` checks `core.c` and `build/jo_core_boot.c`. The generated file keeps its timestamp when its bytes are unchanged. The ordinary SDK suffix rule can reuse `build/jo_core_boot.o`, so a valid stock core object at that path with a later timestamp will be linked on an incremental build while the verified C file still passes. The disc audit compares ELF, raw and disc bytes against one another and has no check for the display request. `build_report.json` records neither the derived input nor the object, and the existing freeze collector therefore preserves only the hash line in `build.log` and the linked output. Recompile this one object from the checked source in each accepted build, record the derived source and object identities in the build report, and retain them with the freeze.

The existing host tests check make's object list and compile flags with dry-run commands, exact source replacement, stock source preservation, idempotent derivation, and rejection of changed SDK/source bytes. Their execution was covered by the startup implementer. This review did not rerun them and excluded the separate codec-validation changes.
