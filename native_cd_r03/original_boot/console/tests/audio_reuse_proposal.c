/* Host-executed proposal only. This file is not linked into the game.
 * The supplied boundary functions model big-endian SCSP accesses; the FNV
 * implementation used by tests consumes the complete real asset prefix. */
static unsigned audio_reuse_proposal(const char *name, unsigned kind,
                                     unsigned caller, unsigned destination,
                                     unsigned bytes)
{
    static const char expected[]="SE_06.BIN";
    unsigned i;
    if(!name || kind!=1u || caller!=0x06009994u || destination!=0x25a0b000u
       || bytes!=418364u) return 0;
    for(i=0;i<sizeof(expected);++i) if(name[i]!=expected[i]) return 0;
    if(audio_read32(0x25a0b00cu)!=0x008e00b2u
       || audio_prefix_fnv(destination,418362u)!=0x49bf93fbu) return 0;
    audio_write16(0x25a7123au,0xff37u);
    return 1;
}
