#include "kit_cache.h"
#include "../backend/twc_cd.h"

#ifndef TWC_KIT_CACHE_R8
#define TWC_KIT_CACHE_R8(a) (*(volatile unsigned char *)(a))
#define TWC_KIT_CACHE_R16(a) (*(volatile unsigned short *)(a))
#define TWC_KIT_CACHE_R32(a) (*(volatile unsigned *)(a))
#endif
#ifndef TWC_KIT_CACHE_DATA
#define TWC_KIT_CACHE_DATA ((void *)TWC_KIT_CACHE_BASE)
#define TWC_KIT_CACHE_METADATA ((void *)TWC_KIT_CACHE_META)
#define TWC_KIT_CACHE_ADDRESS(p) ((unsigned long)(p))
#endif

typedef struct {
    unsigned fnv;
    unsigned key;
} CacheLine;
typedef struct {
    CacheLine line[TWC_KIT_CACHE_SLOTS];
    unsigned hits, misses;
} CacheMetadata;
typedef char cache_metadata_is_32_bytes[(sizeof(CacheMetadata) == 32) ? 1 : -1];

/* Zero releases ownership;1..3 also encode the next FIFO slot plus one. */
volatile unsigned twc_kit_cache_active;

void twc_kit_cache_reset(void) { twc_kit_cache_active = 0; }

/* Entry85e6 also runs the versus screen. The exact suspended frame, not
 * the entry alone, proves the selector lifetime. Read only a fixed stack
 * address after validating SP; never dereference an untrusted task SP. */
static unsigned __attribute__((noinline,noclone)) eligible(volatile unsigned *task)
{
    unsigned pr;
    if (TWC_KIT_CACHE_R8(0x060792a5u) != 5u
        || TWC_KIT_CACHE_R16((unsigned long)task) != 0x80u
        || TWC_KIT_CACHE_R32((unsigned long)(task+2)) != 0x060085e6u
        || TWC_KIT_CACHE_R32((unsigned long)(task+1)) != 0x060c77a8u
        || TWC_KIT_CACHE_R32((unsigned long)(task+3)) != 0x060c7400u) return 0;
    pr = TWC_KIT_CACHE_R32(0x060c77a8u);
    return pr == 0x06051bb8u || pr == 0x06051d30u;
}

static unsigned access_cache(const char *name, void *buffer, unsigned bytes,
                             unsigned *hash, unsigned store)
{
    volatile CacheMetadata *m = TWC_KIT_CACHE_METADATA;
    unsigned k, i, chosen, p;
    unsigned *cached, *out;
    const unsigned *in;
    /* Reuse the reader's exact-name parser; this performs no CD access. */
    k = twc_cd_kit_key(name);
    p = TWC_KIT_CACHE_ADDRESS(buffer) & 0x1fffffffu;
    /* Invalidate on EVERY non-kit read, including MSG_OUT, before it can
     * overwrite the borrowed reservation. For exact kits the actual write
     * is55668 bytes, even when the kernel's capacity extends into our cache. */
    if (!eligible((volatile unsigned *)0x06078058u) || !k || (p != 0x0028c000u && p != 0x0029a000u)
        || (store && bytes != TWC_KIT_CACHE_BYTES)) {
        twc_kit_cache_reset();
        return 0;
    }
    /* These are the original two kit staging bases. The cache never
     * bypasses the importer or writes decoded words directly to VRAM. */
    if (!hash || bytes < TWC_KIT_CACHE_BYTES) return 0;
    if (!twc_kit_cache_active) {
        volatile unsigned *clear = TWC_KIT_CACHE_METADATA;
        for (i = 0; i < sizeof(*m) / sizeof(*clear); ++i) clear[i] = 0;
        twc_kit_cache_active = 1;
    }
    for (chosen = 0; chosen < TWC_KIT_CACHE_SLOTS; ++chosen)
        if (m->line[chosen].key == k) break;
    if (chosen == TWC_KIT_CACHE_SLOTS) {
        if (!store) { ++m->misses; return 0; }
        chosen = twc_kit_cache_active - 1u;
        if (chosen >= TWC_KIT_CACHE_SLOTS) chosen = 0;
        twc_kit_cache_active = chosen + 1u == TWC_KIT_CACHE_SLOTS ? 1u : chosen + 2u;
    }
    cached = (unsigned *)TWC_KIT_CACHE_DATA + chosen * (TWC_KIT_CACHE_BYTES / 4u);
    if (store) {
        m->line[chosen].key = 0;
        out = cached; in = buffer;
    } else {
        out = buffer; in = cached;
        *hash = m->line[chosen].fnv;
        ++m->hits;
    }
    for (i = 0; i < TWC_KIT_CACHE_BYTES / 4u; ++i) out[i] = in[i];
    if (store) {
        m->line[chosen].fnv = *hash;
        m->line[chosen].key = k;
    }
    return TWC_KIT_CACHE_BYTES;
}

unsigned twc_kit_cache_get(const char *name, void *dst, unsigned capacity,
                          unsigned *expected_fnv)
{ return access_cache(name, dst, capacity, expected_fnv, 0); }

void twc_kit_cache_put(const char *name, const void *src, unsigned size,
                       unsigned verified_fnv)
{ (void)access_cache(name, (void *)src, size, &verified_fnv, 1); }
