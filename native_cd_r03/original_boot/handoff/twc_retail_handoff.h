#ifndef TWC_RETAIL_HANDOFF_H
#define TWC_RETAIL_HANDOFF_H

/* Freestanding SH2 C ABI. Normal callee-saved registers and PR are preserved.
 * Call only after the loader has stopped slave, DMA and VDP1 work and settled
 * manual framebuffer mode. No Jo call or interrupt handler may remain active.
 *
 * Returns0 after installing retail-compatible interrupt defaults and turning
 * sound and display off. Every profile retires the bootstrap bitmap here,
 * before interrupts are unmasked and before original filesystem/SGL setup.
 * Filesystem initialization must not repeat this video handoff. On success SR=0,
 * VBR=06000000, GBR=fffffe00, SP is
 * balanced. The original game's next trampoline sets its own SP/GBR/cache.
 * On failure returns a nonzero code with interrupts masked; caller must trap.
 * A wrapper at private slot628 must check the result before returning.
 * Supported retail BIOS: mpr-17933 SHA256
 * 96e106f740ab448cf89f0dd49dfbac7fe5391cb6bd6e14ad5e3061c13330266f.
 */
unsigned twc_retail_handoff_reset(void);

#ifndef TWC_HANDOFF_R32
#define TWC_HANDOFF_R32(A) (*(volatile unsigned *)(A))
#endif
static inline void twc_retail_handoff_bus_defaults(void)
{
#if TWC_TARGET_SAROO
    /* SAROO's native clock hook restores this cart-bus timing. Do not replace
     * it with the ST-V setting during the independent game handoff. */
    TWC_HANDOFF_R32(0x25fe00b0u) = 0x38803880u;
#else
    TWC_HANDOFF_R32(0x25fe00b0u) = 0x1ff01ff0u;
#endif
    TWC_HANDOFF_R32(0x25fe00b4u) = 0x1ff01ff0u;
    TWC_HANDOFF_R32(0x25fe00b8u) = 0x1fu;
}

#ifndef TWC_HANDOFF_R16
#define TWC_HANDOFF_R16(A) (*(volatile unsigned short *)(A))
#endif
#ifndef TWC_HANDOFF_WAIT_LIMIT
#define TWC_HANDOFF_WAIT_LIMIT 0x01000000u
#endif
static inline unsigned twc_retail_handoff_display_off(void)
{
    unsigned mode=TWC_HANDOFF_R16(0x25f80000u);
    if (mode & 0x8000u) {
        unsigned n=TWC_HANDOFF_WAIT_LIMIT;
        while (!(TWC_HANDOFF_R16(0x25f80004u) & 8u) && --n) { }
        if (!n) return 0x62803u;
        TWC_HANDOFF_R16(0x25f80000u)=(unsigned short)(mode & 1u);
    }
    return 0u;
}

#endif
