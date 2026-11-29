# Run 01: first original service reached; framebuffer selection was not stable

The captured CPU PC is `0x002f0502`. The report records phase 6, error 0, PR `0x06004032`, SR `0xf1` and completed quiesce mask `0x3f`. The original entry and call boundary were reached. BSS clearing and initialized-program identity pass; retained BIOS RAM hashes before and after are both `bc902dff`. The VDP count is `0x2501`, so the aggregate validation mask is `0x0b`, not `0x0f`. This run does not pass the complete probe.

Independent inspection of the serialized VDP1 memory identifies where the discrepancy lives:

| Memory | Nonzero longwords | Of which A5 sentinels |
|---|---:|---:|
| 512 KiB VDP1 VRAM | 0 | 0 |
| Framebuffer 0, 256 KiB | 14,560 | 12,007 |
| Framebuffer 1, 256 KiB | 12,576 | 9,549 |

`vdp_memory_analysis.json` records hashes and distributions. The framebuffer remnants appear in complementary ranges, including row tails outside the 320-pixel erase width. Captured `PTMR=0` and `DrawingActive=0` show that plotting stopped, but `FBCR=0` left automatic framebuffer changes enabled. The trap's scan also took time while the mapping continued changing, so its count need not equal either framebuffer's later captured count.

This explanation is supported by the emulator's own source: CPU framebuffer reads and writes select `FBDrawWhich`; the automatic swap condition checks FBCR's FCM bit independently of PTMR. The Sega VDP1 manual describes FCM/FCT timing and the transition from automatic to manual change. References:

- [Mednafen 1.32.1 `src/ss/vdp1.cpp`](https://sources.debian.org/src/mednafen/1.32.1%2Bdfsg-2/src/ss/vdp1.cpp/): source lines around 950–1010 for frame changes, 1125 for FBCR writes, and 1260–1290 for CPU framebuffer access. The exact expressions, rather than the approximate presentation line numbers, are the relevant evidence.
- [Sega VDP1 User's Manual, ST-013-R3-061694](https://antime.kapsi.fi/sega/files/ST-013-R3-061694.pdf), section 4.2, printed pages 38–41, especially the FBCR mode table and automatic-to-manual change example.

The correction is confined to the loader handoff: after stopping VDP1 drawing, wait for a fresh VBlank-out, request manual change with FBCR=3, then wait for the next VBlank-out and following HBlank interval before touching framebuffer memory. This allows the one requested swap to settle and holds the CPU-visible bank thereafter. The original program payload, its single service-pointer literal patch, transition blob and validation loop remain unchanged.

Run 02 must demonstrate this correction. The state inspector additionally checks FBCR=3 with no pending manual swap and independently verifies all VRAM plus the stable CPU-visible framebuffer. It deliberately makes no claim that the other framebuffer was cleared by the original loop: that loop exposes only one 256 KiB bank through its CPU address range.
