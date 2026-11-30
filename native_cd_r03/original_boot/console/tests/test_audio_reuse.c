#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../common/twc_fnv.h"

#define SIZE 418364u
#define PREFIX 418362u
static unsigned char original[SIZE], memory[SIZE+16], saved[SIZE+16];
static unsigned fnv_calls, stores;

static unsigned hash(const unsigned char *p, unsigned bytes)
{
    unsigned value=2166136261u;
    while(bytes--) value=(value^*p++)*16777619u;
    return value;
}
unsigned audio_read32(unsigned address)
{
    unsigned n=address-0x25a0b000u;
    if(n!=12u) abort();
    return ((unsigned)memory[n]<<24)|((unsigned)memory[n+1]<<16)
        |((unsigned)memory[n+2]<<8)|memory[n+3];
}
unsigned audio_prefix_fnv(unsigned address,unsigned bytes)
{
    if(address!=0x25a0b000u || bytes!=PREFIX) abort();
    ++fnv_calls;
    return twc_fnv1a32(memory,bytes);
}
void audio_write16(unsigned address,unsigned value)
{
    if(address!=0x25a7123au || value!=0xff37u) abort();
    ++stores; memory[PREFIX]=(unsigned char)(value>>8); memory[PREFIX+1]=(unsigned char)value;
}
#define TWC_AUDIO_REUSE_READ32(a) audio_read32(a)
#define TWC_AUDIO_REUSE_PREFIX_FNV(a,n) audio_prefix_fnv(a,n)
#define TWC_AUDIO_REUSE_WRITE16(a,v) audio_write16(a,v)
#include "../audio_reuse.c"

/* Exercise the linked helper with the same fixed-width request record as
 * read_file. The physical reader is intentionally outside this host test. */
static unsigned audio_reuse_proposal(const char *name, unsigned kind,
                                     unsigned caller, unsigned destination,
                                     unsigned bytes)
{
    TwcFsRecord record = {0};
    TwcFsRecord before;
    unsigned result, i;
    if (!name) return twc_audio_reuse(NULL);
    record.kind = kind; record.caller = caller;
    record.destination = destination; record.file_bytes = bytes;
    record.lba = 0x1234u; record.result = 0xffffffffu;
    for (i = 0; i < sizeof(record.name); ++i) {
        record.name[i] = name[i];
        if (!name[i]) break;
    }
    before = record;
    result = twc_audio_reuse(&record);
    if (result) {
        if (result != 0x78ab7ea1u || record.lba != 0) abort();
        before.lba = 0;
    }
    if (memcmp(&before, &record, sizeof(record))) abort();
    return result != 0;
}

#define CHECK(c) do {if(!(c)){fprintf(stderr,"line%d: %s\n",__LINE__,#c);return 1;}}while(0)
static void reset(void)
{
    memcpy(memory,original,SIZE); memset(memory+SIZE,0xa5,16);
    memory[PREFIX]=0; memory[PREFIX+1]=8;
    fnv_calls=stores=0;
}

int main(int argc,char **argv)
{
    FILE *f;unsigned i;
    if(argc!=2) return 2;
    f=fopen(argv[1],"rb");if(!f)return 3;
    if(fread(original,1,SIZE,f)!=SIZE || fgetc(f)!=EOF)return 4;
    fclose(f);
    CHECK(hash(original,SIZE)==0x78ab7ea1u);
    CHECK(hash(original,PREFIX)==0x49bf93fbu);
    reset();
    CHECK(audio_reuse_proposal("SE_06.BIN",1,0x06009994u,0x25a0b000u,SIZE)==1);
    CHECK(fnv_calls==1 && stores==1 && !memcmp(memory,original,SIZE));
    CHECK(hash(memory,SIZE)==0x78ab7ea1u);
    for(i=SIZE;i<SIZE+16;++i) CHECK(memory[i]==0xa5);
    /* The unchanged sequence load is allowed to own this overlapping word. */
    memory[PREFIX]=0;memory[PREFIX+1]=8;
    CHECK(hash(memory,SIZE)==0xfe0f5c8bu);
    for(i=0;i<9;++i){
        const char *name="SE_06.BIN";unsigned kind=1,caller=0x06009994u,dst=0x25a0b000u,bytes=SIZE;
        reset();
        switch(i){
        case 0:name="SE_07.BIN";break;case 1:name="se_06.bin";break;
        case 2:name="SE_06.BIN.EXTRA";break;case 3:name=NULL;break;
        case 4:kind=2;break;case 5:caller+=2;break;case 6:dst+=2;break;
        case 7:bytes-=2;break;case 8:bytes+=4;break;
        }
        memcpy(saved,memory,sizeof(saved));
        CHECK(audio_reuse_proposal(name,kind,caller,dst,bytes)==0);
        CHECK(!fnv_calls && !stores && !memcmp(saved,memory,sizeof(saved)));
    }
    /* Cold memory and other bank fingerprints never pay for a full scan. */
    { static const unsigned word[]={0,0x011a015e,0x00000000,0x008800ac,0x01b001d4,0x008e0112};
      for(i=0;i<sizeof(word)/sizeof(word[0]);++i){
        reset();memory[12]=(unsigned char)(word[i]>>24);memory[13]=(unsigned char)(word[i]>>16);
        memory[14]=(unsigned char)(word[i]>>8);memory[15]=(unsigned char)word[i];
        memcpy(saved,memory,sizeof(saved));
        CHECK(!audio_reuse_proposal("SE_06.BIN",1,0x06009994u,0x25a0b000u,SIZE));
        CHECK(!fnv_calls && !stores && !memcmp(saved,memory,sizeof(saved)));
      }
    }
    /* A matching fingerprint still rejects these corruptions anywhere in
     * the checked prefix. FNV32 is not a collision-free identity proof. */
    { static const unsigned off[]={0,16,0x10000,PREFIX-1};
      for(i=0;i<sizeof(off)/sizeof(off[0]);++i){
        reset();memory[off[i]]^=0x5a;memcpy(saved,memory,sizeof(saved));
        CHECK(!audio_reuse_proposal("SE_06.BIN",1,0x06009994u,0x25a0b000u,SIZE));
        CHECK(fnv_calls==1 && !stores && !memcmp(saved,memory,sizeof(saved)));
      }
    }
    /* Any old overlap word is reconstructed only after prefix verification. */
    reset();memory[PREFIX]=0x12;memory[PREFIX+1]=0x34;
    CHECK(audio_reuse_proposal("SE_06.BIN",1,0x06009994u,0x25a0b000u,SIZE));
    CHECK(!memcmp(memory,original,SIZE));
    puts("21 checked production reuse/fallback cases; physical reader tested separately");
    return 0;
}
