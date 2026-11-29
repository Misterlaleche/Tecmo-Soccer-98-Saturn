#include "crt_math.h"
#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>

static TwcCrtWord get(const unsigned char *p)
{
    return ((TwcCrtWord)p[0] << 24) | ((TwcCrtWord)p[1] << 16)
         | ((TwcCrtWord)p[2] << 8) | p[3];
}

static void put(unsigned char *p, TwcCrtWord v)
{
    p[0] = (unsigned char)(v >> 24); p[1] = (unsigned char)(v >> 16);
    p[2] = (unsigned char)(v >> 8); p[3] = (unsigned char)v;
}

/* Independent host oracle: decode to signed 64-bit arithmetic, translate the
 * sampling equations, then encode. Production uses unsigned 32-bit modulo
 * arithmetic and does not require 64-bit target helpers. */
static long long decode_increment(TwcCrtWord raw, unsigned useful_bits)
{
    unsigned long long value = ((unsigned long long)raw >> 6)
                             & ((1ULL << useful_bits) - 1u);
    long long signed_value = (long long)value;
    if (value & (1ULL << (useful_bits - 1u)))
        signed_value -= (1LL << useful_bits);
    return signed_value * 64;
}

static void check_equation(const unsigned char *before, const unsigned char *after,
                           unsigned out, unsigned ix, unsigned iy,
                           unsigned bits, TwcCrtWord mask, int x, int y)
{
    long long a = decode_increment(get(before + ix), bits);
    long long b = decode_increment(get(before + iy), bits);
    unsigned h, v;
    /* The output sample at (h+x,v+y) must read the same source point as
     * the original sample at (h,v), modulo the hardware field width. */
    for (h = 0; h < 352; h += 31) {
        for (v = 0; v < 224; v += 29) {
            long long old_sample = (long long)(get(before + out) & mask)
                                 + a * (int)h + b * (int)v;
            long long new_sample = (long long)(get(after + out) & mask)
                                 + a * ((int)h+x) + b * ((int)v+y);
            assert(((TwcCrtWord)old_sample & mask) == ((TwcCrtWord)new_sample & mask));
        }
    }
    assert((get(before + out) & ~mask) == (get(after + out) & ~mask));
}

static void rotation_cases(void)
{
    unsigned char source[0x60], result[0x60];
    int x, y;
    unsigned i;
    memset(source, 0xa5, sizeof source);
    put(source + 0x00, 0x00000000u); put(source + 0x04, 0x00000000u);
    put(source + 0x0c, 0); put(source + 0x10, 0x00010000u);
    put(source + 0x14, 0x00010000u); put(source + 0x18, 0);
    put(source + 0x54, 0xbfaf5c62u); put(source + 0x58, 0x00040cacu);
    put(source + 0x5c, 0);
    memcpy(result, source, sizeof result);
    twc_crt_transform(result, 0, 0);
    assert(!memcmp(source, result, sizeof result));
    twc_crt_transform(result, 4, -3);
    assert(get(result) == 0x1ffc0000u);
    assert(get(result + 4) == 0x00030000u);
    assert(get(result + 0x54) == 0xbfbb81e2u);

    /* Arbitrary non-identity TV rotation and signed coefficient increments,
     * with deliberately set ignored bits: tests the general transformation. */
    put(source + 0x00, 0xf234567bu); put(source + 0x04, 0x8123453fu);
    put(source + 0x0c, 0xfffe8043u); put(source + 0x10, 0xfffd0081u);
    put(source + 0x14, 0x0001407fu); put(source + 0x18, 0x00008022u);
    put(source + 0x54, 0xfffff0ffu); put(source + 0x58, 0xfff10cacu);
    put(source + 0x5c, 0x00077f81u);
    for (x = -16; x <= 16; ++x) {
        for (y = -16; y <= 16; ++y) {
            memcpy(result, source, sizeof result);
            twc_crt_transform(result, x, y);
            check_equation(source, result, 0, 0x14, 0x0c, 13, 0x1fffffc0u, x, y);
            check_equation(source, result, 4, 0x18, 0x10, 13, 0x1fffffc0u, x, y);
            check_equation(source, result, 0x54, 0x5c, 0x58, 20, 0xffffffc0u, x, y);
            for (i = 0; i < sizeof result; ++i)
                if (i >= 8 && (i < 0x54 || i >= 0x58))
                    assert(result[i] == source[i]);
        }
    }
}

static void normal_cases(void)
{
    assert(twc_crt_normal_scroll(0, 0x10000u, 8) == 0x07f80000u);
    assert(twc_crt_normal_scroll(0, 0x10000u, -8) == 0x00080000u);
    assert(twc_crt_normal_scroll(0x000180a5u, 0x00018055u, 2) == 0x07fe80a5u);
    assert(twc_crt_normal_scroll(0xf23456a5u, 0xffffffffu, 0) == 0xf23456a5u);
}

static void line_cases(void)
{
    TwcCrtWord out = 0;
    assert(twc_crt_line_scroll_translate(0x12f2f400u, 0x02, 8, &out));
    assert(out == 0x12f2f3f0u); /* Byte base moves backwards by8*4=32. */
    assert(twc_crt_line_scroll_translate(0x12f2f400u, 0x02, -8, &out));
    assert(out == 0x12f2f410u);
    assert(twc_crt_line_scroll_translate(0x12f2f400u, 0x1e, 8, &out));
    assert(out == 0x12f2f3e8u); /* 3 components, interval2. */
    out = 0x12345678u;
    assert(!twc_crt_line_scroll_translate(0x12f2f400u, 0x22, 2, &out));
    assert(out == 0x12345678u); /* Interval4 cannot represent shift2. */
    assert(twc_crt_line_scroll_translate(0x12f2f400u, 0x22, -4, &out));
    assert(out == 0x12f2f402u);
    assert(twc_crt_line_scroll_translate(0x12f2f401u, 0x00, 31, &out));
    assert(out == 0x12f2f401u);
    assert(twc_crt_line_scroll_translate(0, 0x02, 2, &out));
    assert(out == 0x0007fffcu); /* Hardware word-address wrap. */
}

int main(void)
{
    assert(UINT_MAX == 0xffffffffu);
    rotation_cases(); normal_cases(); line_cases();
    puts("CRT arithmetic PASS: 1089 XY settings, affine/coefficient identity, bit widths, scroll units and line phase");
    return 0;
}
