#include "motion_reuse.h"
#include "transport.h"

unsigned twc_motion_reuse(volatile TwcFsRecord *record, unsigned capacity)
{
    static const char name[] = "MOTION.DAT";
    const volatile u8 *first = (const volatile u8 *)0x00238000u;
    unsigned i;
    if (record->kind != 1u || record->caller != 0x060078b2u
        || record->destination != 0x00200000u || record->file_bytes != 294620u
        || capacity < 547512u)
        return 0;
    for (i = 0; i < sizeof(name); ++i)
        if (record->name[i] != name[i]) return 0;
    /* Reject cold TEXGM staging with a single aligned bus read. */
    unsigned word = TWC_FNV_READ32(first);
#if __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__
    word = __builtin_bswap32(word);
#endif
    if (word != 0x32ffecfau || twc_kernel_fnv(first, 0x2f800u) != 0xf693f265u
        || twc_kernel_fnv((const volatile u8 *)0x00274800u, 0x112b8u) != 0x904ba7b3u)
        return 0;

    twc_transport_unpack(TWC_STREAM_MOTION_PREFIX, (void *)0x00200000u);
    twc_transport_unpack(TWC_STREAM_MOTION_PATCH, (void *)0x00267800u);
    /* The logical LBA is the MOTION catalog entry. CD counters account for
     * the physical STREAMS transfers; LBA zero denotes a no-I/O cache hit. */
    record->file_bytes = 547512u;
    return 0xb3b80281u;
}
