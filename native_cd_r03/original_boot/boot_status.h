#ifndef TWC_BOOT_STATUS_H
#define TWC_BOOT_STATUS_H

/* Jo Engine 2026.7's existing NBG0 console, not a display initializer:
 * 64x64 one-word cells at 0x25e76000, 8x8/4bpp font at 0x25e60000,
 * PNCN0=0xc00c, palette 0. Each plain ASCII character is its cell value.
 * These cache-through 16-bit stores need no Jo code, callbacks, IRQ or DMA.
 *
 * The original startup leaves this VDP2 map/font intact until first reset.
 * Only reset errors 62801..62803 return before the handoff blanks VDP2.
 * Later game video modes do NOT share this layout: never use this as a
 * generic kernel trap renderer. No runtime state or new BSS is required.
 */
#define TWC_BOOT_STATUS_CELLS(X, Y) \
    ((volatile unsigned short *)0x25e76000u + 64u * (Y) + (X))
#define TWC_BOOT_STATUS_STAGE TWC_BOOT_STATUS_CELLS(7u, 17u)
#define TWC_BOOT_STATUS_LABEL TWC_BOOT_STATUS_CELLS(16u, 17u)
#define TWC_BOOT_STATUS_FLAGS TWC_BOOT_STATUS_CELLS(7u, 18u)
#define TWC_BOOT_STATUS_ERROR TWC_BOOT_STATUS_CELLS(20u, 18u)
#define TWC_BOOT_STATUS_RESET TWC_BOOT_STATUS_CELLS(7u, 19u)
#define TWC_BOOT_STATUS_FRAMES TWC_BOOT_STATUS_CELLS(8u, 24u)

static inline void twc_boot_status_hex(volatile unsigned short *cells,
                                       unsigned value)
{
    unsigned i;
    for (i = 0; i < 8u; ++i) {
        unsigned digit = value & 15u;
        cells[7u - i] = (unsigned short)(digit < 10u ? '0' + digit : 'A' + digit - 10u);
        value >>= 4;
    }
}

/* The stage label occupies columns 16..37. Pad after shorter labels. */
static inline void twc_boot_status_label(volatile unsigned short *cells,
                                         const char *text)
{
    unsigned i;
    for (i = 0; i < 22u; ++i) {
        unsigned char character = (unsigned char)*text;
        if (character != 0u) ++text;
        cells[i] = character != 0u ? character : ' ';
    }
}

static inline void twc_boot_status_reset(volatile unsigned short *cells,
                                         unsigned reset_calls, unsigned result)
{
    if (reset_calls == 1u && result - 0x62801u < 3u)
        twc_boot_status_hex(cells, result);
}

#endif
