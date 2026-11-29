# Tecmo World Cup ’98: Saturn MODE/CD, R03

## Authorized objective

Continue the real Saturn port using the complete verified `twcup98` ROM and the supplied Jo Engine. MODE/CD is fixed. R01 helper execution and R02 input forensics are prior checkpoints, not completion of the game port.

## Current implementation

1. Decode the original protected logo/title streams on the host, retaining their original palettes, texture descriptors and pixels. Verify the complete source chips, bounds and exact output contract. Export other bounded resources without guessing their interpretation.
2. Load those real resources from a Saturn CD image. Execute bounded original palette/texture importer code through documented relocation and memory limits where feasible, then display the resulting textures with the Saturn VDPs.
3. Preserve original startup investigation separately. Establish precise missing BIOS/services and memory ownership before loading the whole program over the active loader. Do not silently substitute a new game loop for the original match engine.
4. Compile SH-2 code, audit the actual ISO/BIN sectors and memory map, boot the frozen image in Mednafen, independently inspect state and capture actual output. A usable title screen does not establish gameplay, audio, or real MODE hardware validation.
5. Package source, reproducible preparation/build tools, executable milestone and the measured evidence. State the remaining boundary plainly.

## Ownership

- `asset_tools/`, `assets/`: protection decode and original asset interpretation.
- `runtime/`: Saturn CD runtime and display integration.
- `boot_analysis/`: original code contracts, relocation components and main startup investigation.
- `tools/`, `reference/`, evidence, integration and delivery: root.

## Verified inputs for this continuation

- `project_sources/03-joengine-2026.7-1-.zip`: 166,457,630 bytes; SHA-256 `f3e6de2bb77660daa87d77068de1f6335a96b367373b8c76a302d1b371b46532`. Present locally and usable; extracted SDK exists.
- `project_sources/07-twcup98-2.zip`: selected complete World Cup archive. All five raw chips are verified in `intake_r02/recovered/`; R02 manifest remains authoritative.
- Retail Saturn BIOS `project_sources/02-mpr-17933-2-.bin` is used for emulator validation only and is not distributed in the milestone package.

## Completion criteria for a game port

The original match loop must run with working controller mapping, resources, protection-dependent game state, sound and measured native timing. This file does not relax those criteria. The deliverable status must reflect what was actually executed.
