#include "lz_codec.h"

static __attribute__((always_inline)) inline unsigned word(const unsigned char *p)
{
    unsigned value=*(const unsigned *)p;
#if __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
    value=__builtin_bswap32(value);
#endif
    return value;
}

/* Word alignment is checked by twc_lz_unpack. Read the stored big-endian
 * logical representation on both SH-2 and the little-endian host tests. */
typedef short __attribute__((may_alias)) MotionWord;

static inline short motion_word(short value)
{
#if __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
    return __builtin_bswap16(value);
#else
    return value;
#endif
}

static __attribute__((noinline,noclone)) void twc_motion_unpredict(void *destination, unsigned bytes)
{
    unsigned long address = (unsigned long)destination;
    unsigned long end = address + bytes;
    for (; address + 228u < end; address += 2) {
        MotionWord *p = (MotionWord *)address;
        int value = motion_word(p[114]) + 2*motion_word(p[57]) - motion_word(p[0]);
        p[114] = motion_word((short)value);
    }
}

unsigned twc_lz_unpack(void *destination, unsigned *bytes, unsigned capacity)
{
    unsigned char *p=(unsigned char *)destination;
    unsigned stored=*bytes, raw, in, prefix, expected, out, n, distance, control, magic;
    /* Containers and CPU work-RAM destinations are word-aligned. Check both
     * before reading the big-endian footer with native SH2 long loads. */
    if (!p || ((unsigned long)p & 3u) || (stored & 3u)
        || stored<20 || stored>capacity)
        return TWC_LZ_ERROR;
    magic=word(p+stored-20);
    if (magic-TWC_LZ_MAGIC > 1u) return TWC_LZ_ERROR;
    raw=word(p+stored-16); in=word(p+stored-12);
    prefix=word(p+stored-8); expected=word(p+stored-4);
    if ((magic==TWC_MOTION_MAGIC && (raw&1)) || raw>capacity || in>stored-20 || stored-20-in>3 || prefix>in || prefix>raw
        || !expected || expected==TWC_LZ_ERROR) return TWC_LZ_ERROR;
    for (n=in; n<stored-20; ++n) if (p[n]) return TWC_LZ_ERROR;
    out=raw;
    while (out>prefix) {
        if (in<=prefix) return TWC_LZ_ERROR;
        control=p[--in];
        if (control&128) {
            n=(control&127)+3;
            if (in-prefix<2) return TWC_LZ_ERROR;
            distance=(unsigned)p[--in]<<8; distance|=p[--in];
            if (!distance || distance>raw-out || n>out-prefix || out-n<in)
                return TWC_LZ_ERROR;
            while (n--) { --out; p[out]=p[out+distance]; }
        } else {
            n=control+1;
            if (n>in-prefix || n>out-prefix || out<in) return TWC_LZ_ERROR;
            while (n--) p[--out]=p[--in];
        }
    }
    if (in!=prefix) return TWC_LZ_ERROR;
    if (magic==TWC_MOTION_MAGIC) twc_motion_unpredict(p,raw);
    *bytes=raw;
    return expected;
}
