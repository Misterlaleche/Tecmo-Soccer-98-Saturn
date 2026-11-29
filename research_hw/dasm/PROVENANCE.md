# Analysis disassembler

The unmodified files sh_dasm.cpp and sh_dasm.h were fetched from the primary MAME repository at commit dc524e15acfddf13d94455a0c59e7a8ae36ee228.

- https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/devices/cpu/sh/sh_dasm.cpp
- cpp blob SHA: 016d3022708993e81f2914de43b7783399687ebb
- https://github.com/mamedev/mame/blob/dc524e15acfddf13d94455a0c59e7a8ae36ee228/src/devices/cpu/sh/sh_dasm.h
- header blob SHA: 2b29187ee737b4ba7362e715a44e965312f180f0

Both files declare BSD-3-Clause and copyright holders Juergen Buchmueller, R. Belmont.
emu.h and main.cpp are analysis-only local wrappers. SH-2 mode is selected explicitly.
The wrapper does not execute instructions, emulate devices, or establish reachability.
All annotations must distinguish literal pools/data from executed instructions.

