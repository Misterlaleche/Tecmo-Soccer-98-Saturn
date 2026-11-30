#include "audio_reuse.h"

#ifndef TWC_AUDIO_REUSE_READ32
#define TWC_AUDIO_REUSE_READ32(a) (*(volatile unsigned *)(a))
#define TWC_AUDIO_REUSE_WRITE16(a,v) (*(volatile unsigned short *)(a) = (v))
#endif
#ifndef TWC_AUDIO_REUSE_PREFIX_FNV
static unsigned prefix_fnv(unsigned address, unsigned bytes)
{
    return twc_fnv1a32((const volatile unsigned char *)address, bytes);
}
#define TWC_AUDIO_REUSE_PREFIX_FNV(a,n) prefix_fnv(a,n)
#endif

unsigned twc_audio_reuse(volatile TwcFsRecord *record)
{
    static const char name[] = "SE_06.BIN";
    unsigned i;
    if (!record || record->kind != 1u || record->caller != 0x06009994u
        || record->destination != 0x25a0b000u || record->file_bytes != 418364u)
        return 0;
    for (i = 0; i < sizeof(name); ++i)
        if (record->name[i] != name[i]) return 0;
    if (TWC_AUDIO_REUSE_READ32(0x25a0b00cu) != 0x008e00b2u
        || TWC_AUDIO_REUSE_PREFIX_FNV(0x25a0b000u,418362u) != 0x49bf93fbu)
        return 0;
    /* SEQ intentionally owns this two-byte overlap after the BIN read.
     * Reconstruct the original BIN padding only after checking its complete
     * sample prefix. The normal SEQ read and whole-file FNV remain required. */
    TWC_AUDIO_REUSE_WRITE16(0x25a7123au,0xff37u);
    record->lba = 0u;
    return 0x78ab7ea1u;
}
