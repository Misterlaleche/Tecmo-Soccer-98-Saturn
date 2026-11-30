#include "twc_console.h"

/* The SGL slave also calls the VDP1 publisher. Read shared state and shadows
 * through the uncached aliases; all hardware writes use 16/32-bit widths. */
#define CRT_STATE ((volatile TwcConsoleState *)(TWC_CONSOLE_STATE_ADDRESS | 0x20000000u))
#define V16(a) (*(volatile TwcConsoleU16 *)(a))
#define V32(a) (*(volatile TwcConsoleU32 *)(a))
#define V8(a) (*(volatile TwcConsoleU8 *)(a))
#define SGL_SHADOW 0x260ffcc0u
#define VDP2_REGS 0x25f80000u

/* The second SGL window is emitted through indirect DMA, after this hook has
 * populated these commands. Patch literals06064398/060643a0 to these symbols.
 * Both arrays must reside in the verified persistent console allocation. */
TwcConsoleU32 twc_crt_window1_clip[8]
    __attribute__((section(".console_crt_data"), aligned(4))) = {0};
TwcConsoleU32 twc_crt_window1_local[8]
    __attribute__((section(".console_crt_data"), aligned(4))) = {0};

static TwcConsoleU32 coordinate_pair(TwcConsoleU32 p, int x, int y)
{
    unsigned nx = (unsigned)((int)(short)(p >> 16) + x);
    unsigned ny = (unsigned)((int)(short)p + y);
    return (nx << 16) | (ny & 0xffffu);
}

static int clipped(int value, int end)
{
    if (value < 0) return 0;
    if (value > end) return end;
    return value;
}

static TwcConsoleU32 clip_pair(TwcConsoleU32 p, int x, int y)
{
    unsigned nx = (unsigned)clipped((int)(short)(p >> 16) + x, 703);
    unsigned ny = (unsigned)clipped((int)(short)p + y, 447);
    return (nx << 16) | ny;
}

/* Replaces only first-window publication06064342..5b. System-clip atVRAM+0
 * remains physical. The assembly gateway restores the surrounding SGL ABI. */
void twc_console_vdp1_publish(void)
{
    volatile TwcConsoleU32 *s = (volatile TwcConsoleU32 *)0x260ffefcu;
    volatile TwcConsoleU32 *d = (volatile TwcConsoleU32 *)0x25c00020u;
    int x = 0, y = 0;
    unsigned i;
    if (CRT_STATE->magic == TWC_CONSOLE_MAGIC) {
        x = 2 * CRT_STATE->x;
        y = 2 * CRT_STATE->y;
    }
    for (i = 0; i < 8; ++i) {
        twc_crt_window1_clip[i] = s[1+i];
        twc_crt_window1_local[i] = s[12+i];
    }
    twc_crt_window1_clip[3] = clip_pair(s[4], x, y);
    twc_crt_window1_clip[5] = clip_pair(s[6], x, y);
    twc_crt_window1_local[3] = coordinate_pair(s[15], x, y);
    d[0] = s[0];
    d[3] = clip_pair(s[3], x, y);
    d[5] = clip_pair(s[5], x, y);
    d[8] = s[11];
    d[11] = coordinate_pair(s[14], x, y);
}

/* Sign-extend a fixed-point increment after discarding its six unused bits.
 * The returned unsigned two's-complement representation keeps multiplies
 * and subtraction defined modulo2^32, including negative CRT settings. */
static TwcConsoleU32 rotation_increment(TwcConsoleU32 value, TwcConsoleU32 sign)
{
    value &= (2u * sign - 1u) & ~63u;
    return (value ^ sign) - sign;
}

static TwcConsoleU32 rotation_value(volatile TwcConsoleU32 *s, unsigned value,
                                   unsigned xi, unsigned yi,
                                   TwcConsoleU32 sign, TwcConsoleU32 mask,
                                   int x, int y)
{
    TwcConsoleU32 old = s[value];
    TwcConsoleU32 delta = (TwcConsoleU32)x * rotation_increment(s[xi], sign)
                       + (TwcConsoleU32)y * rotation_increment(s[yi], sign);
    return (old & ~mask) | ((old - delta) & mask);
}

/* Called by the native VBlank service AFTER original SGL register/RPT DMA.
 * A UI call in active display merely queues the new shared x/y for VBlank.
 * Never modify source shadows or cumulatively offset an already moved value. */
void twc_console_crt_apply(void)
{
    volatile TwcConsoleU16 *s = (volatile TwcConsoleU16 *)SGL_SHADOW;
    volatile TwcConsoleU16 *d = (volatile TwcConsoleU16 *)VDP2_REGS;
    int x, y, dx, dy;
    unsigned n;
    if (CRT_STATE->magic != TWC_CONSOLE_MAGIC || !(d[2] & 8u)
        || V8(0x260ffc13u) || (V8(0x260ffc1bu) & 1u))
        return;
    x = CRT_STATE->x; y = CRT_STATE->y;
    dx = 2*x; dy = 2*y;
    for (n = 0; n < 2; ++n) {
        unsigned at = 0x70u + 16u*n;
        TwcConsoleU32 a = V32(SGL_SHADOW + at);
        TwcConsoleU32 b = V32(SGL_SHADOW + at + 4u);
        TwcConsoleU32 ix = V32(SGL_SHADOW + at + 8u) & 0x0007ff00u;
        TwcConsoleU32 iy = V32(SGL_SHADOW + at + 12u) & 0x0007ff00u;
        V32(VDP2_REGS + at) = (a & ~0x07ffff00u)
                             | ((a - (TwcConsoleU32)dx*ix) & 0x07ffff00u);
        V32(VDP2_REGS + at + 4u) = (b & ~0x07ffff00u)
                                  | ((b - (TwcConsoleU32)dy*iy) & 0x07ffff00u);
        /* Original title/game init fixes each SCRCTL byte at02: one
         * horizontal scroll word-pair per native line. Move its row origin. */
        a = V32(SGL_SHADOW + 0xa0u + 4u*n);
        V32(VDP2_REGS + 0xa0u + 4u*n) = (a & ~0x0007fffeu)
                           | ((a - (TwcConsoleU32)(4*y)) & 0x0007fffeu);
    }
    /* NBG2/3 are normally disabled; keep their integer scroll coherent too. */
    for (n = 0x90u/2u; n < 0x98u/2u; ++n) {
        int shift = (n & 1u) ? dy : dx;
        d[n] = (TwcConsoleU16)((s[n] & ~0x7ffu)
                              | ((s[n] - shift) & 0x7ffu));
    }
    /* Rectangular windows retain their original enable/area/logic. Bounds
     * use the game's one-past fullscreen limit704/448, as original SGL does. */
    for (n = 0xc0u/2u; n < 0xd0u/2u; ++n) {
        int vertical = n & 1u;
        d[n] = (TwcConsoleU16)clipped(s[n] + (vertical ? dy : dx),
                                     vertical ? 448 : 704);
    }
    if ((s[0x20u/2u] & 0x30u) && (s[0x0cu/2u] & 0x0100u)) {
        volatile TwcConsoleU32 *r = (volatile TwcConsoleU32 *)0x260ffe1cu;
        volatile TwcConsoleU32 *out = (volatile TwcConsoleU32 *)V32(0x260ffe14u);
        for (n = 0; n < 2; ++n) {
            out[0] = rotation_value(r, 0, 5, 3, 1u<<18, 0x1fffffc0u, x, y);
            out[1] = rotation_value(r, 1, 6, 4, 1u<<18, 0x1fffffc0u, x, y);
            out[21] = rotation_value(r, 21, 23, 22, 1u<<25, 0xffffffc0u, x, y);
            r += 0x68u/4u; out += 0x80u/4u;
        }
    }
    if (CRT_STATE->screen >= TWC_CONSOLE_OPTIONS && CRT_STATE->screen <= TWC_CONSOLE_CRT) {
        /* Original printer3e110 writes25e7c000, the NBG0 pattern map.
         * Retain NBG0 and its transparency; make all sprite priorities0. */
        d[0x20u/2u] = (TwcConsoleU16)((s[0x20u/2u] & 0xff00u) | 1u);
        for (n = 0xf0u/2u; n < 0xf8u/2u; ++n) d[n] = 0;
    }
    ++CRT_STATE->crt_applies;
}
