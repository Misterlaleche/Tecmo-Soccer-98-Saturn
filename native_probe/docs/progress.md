# Progress: MODE/CD native helper checkpoint

2026-11-29 — Target selected by user: MODE/CD.

Inputs checked: stvbios and segabill ZIPs valid; current twcup98 is byte-identical to the truncated R00 source. No complete fifth data chip supplied yet.

Ruling: continue with intact original program and verified resource banks. The executable milestone is explicitly a CD native-helper diagnostic, not the full game, because it can produce genuine progress without concealing missing game data.

Ruling: use a dedicated scratch project directory rather than a git worktree; there is no existing git repository for this project. Preserve durable deliverables as versioned checkpoint files.

Parallel work started: helper ABI/wrappers; SDK/ISO/emulator environment; cartridge resource catalog and reader ABI.
# R01 completed execution evidence

Target selected by user: MODE/CD, 2026-11-29.

The final native diagnostic source compiles without warnings. Its initialized executable is 37,310 bytes; the verified CD holds that executable and two original helper files totalling 182 bytes. The final image is MODE1/2352, 195 sectors, 458,640 bytes. The independent disc audit checks every payload, EDC/ECC, Saturn IP metadata, CUE reference, and ELF memory bounds.

Mednafen run02 boots the final remastered image in a fresh state with no expansion cartridge. Its screen shows PASS after two automatic passes. Independently decoded work RAM confirms ten original calls, expected identity matrix and flag results, restored GBR/SP/SR, and intact code/guards. The interpreter used to run the console is Mednafen; the diagnostic itself executes the original helper opcodes directly on that emulated SH-2.

Five host payload-preparation tests, eighteen C verifier checks, six catalog tests and eleven independent positive-RAM checks pass. Two reviewers found no blocking helper ABI/relocation issue. This does not validate a full original game startup or physical Saturn/MODE hardware.

`cd_analysis/` establishes 235 catalog records and the original ordinary/protected reader contracts. It preserves the distinction between requested decoded output length and currently unknown encrypted source consumption. The missing chip remains a concrete input blocker, including the observed FBI.DAT dependency.

The source is frozen for R01. ISO timestamps changed during the final rebuild; ELF/raw/IP hashes remained identical. Run02 tests the final disc, rather than treating run01 as execution of an identical image hash.

