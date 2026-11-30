#include "lz_codec.h"

static __attribute__((always_inline)) inline unsigned word(const unsigned char *p)
{
    unsigned value=*(const unsigned *)p;
#if __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
    value=__builtin_bswap32(value);
#endif
    return value;
}

unsigned twc_lz_unpack(void *destination, unsigned *bytes, unsigned capacity)
{
    unsigned char *p=(unsigned char *)destination;
    unsigned stored=*bytes, raw, in, prefix, expected, out, n, distance, control;
    /* Containers and CPU work-RAM destinations are word-aligned. Check both
     * before reading the big-endian footer with native SH2 long loads. */
    if (!p || ((unsigned long)p & 3u) || (stored & 3u)
        || stored<20 || stored>capacity || word(p+stored-20)!=TWC_LZ_MAGIC)
        return TWC_LZ_ERROR;
    raw=word(p+stored-16); in=word(p+stored-12);
    prefix=word(p+stored-8); expected=word(p+stored-4);
    if (raw>capacity || in>stored-20 || stored-20-in>3 || prefix>in || prefix>raw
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
    *bytes=raw;
    return expected;
}
