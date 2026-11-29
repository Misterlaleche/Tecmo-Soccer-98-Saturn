#include "crt_math.h"

static TwcCrtWord read_be32(const TwcCrtByte *p)
{
    return ((TwcCrtWord)p[0] << 24) | ((TwcCrtWord)p[1] << 16)
         | ((TwcCrtWord)p[2] << 8) | p[3];
}

static void write_be32(TwcCrtByte *p, TwcCrtWord v)
{
    p[0] = (TwcCrtByte)(v >> 24);
    p[1] = (TwcCrtByte)(v >> 16);
    p[2] = (TwcCrtByte)(v >> 8);
    p[3] = (TwcCrtByte)v;
}

/* Return the sign-extended fixed-point bit pattern, using unsigned arithmetic
 * so overflow and negative CRT shifts have defined modulo-2^32 behavior. */
static TwcCrtWord increment(const TwcCrtByte *p, TwcCrtWord sign)
{
    TwcCrtWord v = read_be32(p) & ((sign * 2u - 1u) & ~63u);
    return (v ^ sign) - sign;
}

static void shift_word(TwcCrtByte *p, TwcCrtWord delta, TwcCrtWord mask)
{
    TwcCrtWord old = read_be32(p);
    write_be32(p, (old & ~mask) | ((old - delta) & mask));
}

void twc_crt_transform(TwcCrtByte p[TWC_CRT_ROTATION_TABLE_BYTES],
                       int dx_logical, int dy_logical)
{
    TwcCrtWord x = (TwcCrtWord)dx_logical;
    TwcCrtWord y = (TwcCrtWord)dy_logical;
    /* DX/DY and DXst/DYst: sign bit18, six ignored fractional bits.
     * DKAx/DKAst: sign bit25, six ignored fractional bits. */
    shift_word(p + 0x00, x * increment(p + 0x14, 1u << 18)
                        + y * increment(p + 0x0c, 1u << 18), 0x1fffffc0u);
    shift_word(p + 0x04, x * increment(p + 0x18, 1u << 18)
                        + y * increment(p + 0x10, 1u << 18), 0x1fffffc0u);
    shift_word(p + 0x54, x * increment(p + 0x5c, 1u << 25)
                        + y * increment(p + 0x58, 1u << 25), 0xffffffc0u);
}

TwcCrtWord twc_crt_normal_scroll(TwcCrtWord scroll, TwcCrtWord zoom,
                                int native_offset)
{
    TwcCrtWord mask = 0x07ffff00u;
    TwcCrtWord delta = (TwcCrtWord)native_offset * (zoom & 0x0007ff00u);
    return (scroll & ~mask) | ((scroll - delta) & mask);
}

int twc_crt_line_scroll_translate(TwcCrtWord address, unsigned control,
                                  int native_y_offset, TwcCrtWord *result)
{
    unsigned components = ((control >> 1) & 1u) + ((control >> 2) & 1u)
                        + ((control >> 3) & 1u);
    unsigned interval_shift = (control >> 4) & 3u;
    TwcCrtWord mask = 0x0007fffeu;
    TwcCrtWord delta;
    if (!components) {
        *result = address;
        return 1;
    }
    if ((TwcCrtWord)native_y_offset & ((1u << interval_shift) - 1u))
        return 0;
    /* Each enabled component occupies two words per interval. */
    /* A logical shift is sufficient even for a negative offset: its high
     * unsigned quotient bits lie above the 19-bit hardware address field.
     * This also avoids introducing division helpers on the SH-2. */
    delta = ((TwcCrtWord)native_y_offset >> interval_shift) * (2u * components);
    *result = (address & ~mask) | ((address - delta) & mask);
    return 1;
}
