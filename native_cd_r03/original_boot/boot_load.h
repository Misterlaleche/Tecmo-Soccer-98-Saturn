#ifndef TWC_BOOT_LOAD_H
#define TWC_BOOT_LOAD_H

typedef int (*TwcBootRead)(void *, void *, unsigned);
typedef void (*TwcBootProgress)(void *, unsigned, unsigned);

/* The reader supplies exactly the requested bytes or fails. Progress uses
 * completed chunks, with each final chunk withheld until its FNV is valid.
 * No elapsed-time or frame-count input participates in progress. */
static inline unsigned twc_boot_load(void *context, TwcBootRead read,
    void *destination, unsigned bytes, unsigned expected_fnv,
    TwcBootProgress progress, unsigned base, unsigned total)
{
    unsigned offset = 0, hash = 0x811c9dc5u;
    unsigned char *out = (unsigned char *)destination;
    if (progress) progress(context, base, total);
    while (offset < bytes) {
        unsigned count = bytes-offset, i;
        int result;
        if (count > 32768u) count = 32768u;
        result = read(context, out+offset, count);
        if (result != (int)count) return 3u;
        for (i=0; i<count; ++i) {
            hash ^= out[offset+i];
            hash *= 0x01000193u;
        }
        offset += count;
        if (progress && offset < bytes) progress(context, base+offset, total);
    }
    if (hash != expected_fnv) return 4u;
    if (progress) progress(context, base+bytes, total);
    return 0u;
}
#endif
