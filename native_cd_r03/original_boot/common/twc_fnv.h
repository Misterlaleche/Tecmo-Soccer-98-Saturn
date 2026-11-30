#ifndef TWC_FNV_H
#define TWC_FNV_H

#if !defined(__BYTE_ORDER__) || !defined(__ORDER_LITTLE_ENDIAN__) || !defined(__ORDER_BIG_ENDIAN__)
#error FNV bus-word order requires explicit compiler byte-order macros
#endif

#ifndef TWC_FNV_READ8
#define TWC_FNV_READ8(p) (*(p))
#endif
#ifndef TWC_FNV_READ32
typedef unsigned TwcFnvWord __attribute__((__may_alias__));
#define TWC_FNV_READ32(p) (*(const volatile TwcFnvWord *)(p))
#endif

static inline __attribute__((always_inline))
unsigned twc_fnv1a32(const volatile unsigned char *p, unsigned bytes)
{
    unsigned h=2166136261u, word;
    /* Read each byte once, but use aligned bus words for the complete
     * middle. SCSP/VDP RAM is slow when the same bus word is fetched for
     * each byte. Prefix and tail never read beyond the requested extent. */
    while(bytes && ((unsigned long)p & 3u)) {
        h=(h^TWC_FNV_READ8(p++))*16777619u; --bytes;
    }
    while(bytes >= 4u) {
        word=TWC_FNV_READ32(p);
#if __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
        word=__builtin_bswap32(word);
#elif __BYTE_ORDER__ != __ORDER_BIG_ENDIAN__
#error FNV bus-word order is not defined for this compiler
#endif
        h=(h^(word>>24))*16777619u;
        h=(h^((word>>16)&255u))*16777619u;
        h=(h^((word>>8)&255u))*16777619u;
        h=(h^(word&255u))*16777619u;
        p+=4; bytes-=4;
    }
    while(bytes--) h=(h^TWC_FNV_READ8(p++))*16777619u;
    return h;
}
#endif
