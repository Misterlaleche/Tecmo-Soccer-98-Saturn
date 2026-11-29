#ifndef TWC_RETAIL_HANDOFF_H
#define TWC_RETAIL_HANDOFF_H

/* Freestanding SH2 C ABI. Normal callee-saved registers and PR are preserved.
 * Call only after the loader has stopped slave, DMA and VDP1 work and settled
 * manual framebuffer mode. No Jo call or interrupt handler may remain active.
 *
 * Returns 0 after installing retail-compatible interrupt defaults and turning
 * off the display/sound. On success SR=0, VBR=06000000, GBR=fffffe00, SP is
 * balanced. The original game's next trampoline sets its own SP/GBR/cache.
 * On failure returns a nonzero code with interrupts masked; caller must trap.
 * A wrapper at private slot628 must check the result before returning.
 * Supported retail BIOS: mpr-17933 SHA256
 * 96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f.
 */
unsigned twc_retail_handoff_reset(void);

#endif
