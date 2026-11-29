#include "twc_native_backup.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static unsigned checks;
#define CHECK(e) do { ++checks; if (!(e)) { \
 fprintf(stderr, "FAIL line%d: %s\n", __LINE__, #e); exit(1); } } while (0)

static TwcBackupU32 rd(TwcNativeBackup *b, unsigned mode, unsigned off)
{
    TwcBackupU32 v = twc_backup_access(b, mode, TWC_BACKUP_GAME_BASE + off, 0);
    CHECK(b->last_error == 0); return v;
}
static void wr(TwcNativeBackup *b, unsigned mode, unsigned off, TwcBackupU32 value)
{
    TwcBackupU32 r = twc_backup_access(b, mode, TWC_BACKUP_GAME_BASE + off, value);
    CHECK(b->last_error == 0);
    CHECK(r == (mode == 2u ? 0x0600141cu : 0));
}
static TwcBackupU32 checksum(TwcNativeBackup *b)
{
    unsigned i; TwcBackupU32 sum = 0x1234u;
    for (i = 0; i < 106u; ++i) sum += rd(b, 1, i * 8u);
    return sum;
}
static TwcBackupU32 stat(TwcNativeBackup *b, unsigned dense)
{
    TwcBackupU32 r = twc_backup_access(b, 1, TWC_BACKUP_STATS_BASE + 2u*dense, 0);
    CHECK(b->last_error == 0); return r;
}
static void startup_and_layout(void)
{
    TwcNativeBackup b; unsigned i; unsigned char w[0x300] = {0};
    w[0xb8] = 0x1a; w[0xb9] = 1;
    memset(&b, 0xa5, sizeof(b));
    CHECK(twc_backup_init(&b,w) == 0);
    CHECK(sizeof(b) == 552u);
    CHECK(twc_backup_base(&b,0) == TWC_BACKUP_GAME_BASE && !b.last_error);
    CHECK(twc_backup_base(&b,1) == 0 && b.last_error == TWC_BACKUP_BAD_SLOT);
    CHECK(checksum(&b) == 0x1234u && rd(&b,1,0x350u) == 0);
    CHECK(checksum(&b) != rd(&b,1,0x350u)); /* original invalid-block path */
    for (i=0;i<128u;++i) wr(&b,3,8u*i,0); /* exact game clear span */
    /* Synthetic score fixture follows original21-record,2-long layout.
       It is test data, never a claimed recovered default-score table. */
    for (i=0;i<21u;++i) {
        wr(&b,3,0x200u+16u*i,0x41424300u+i);
        wr(&b,3,0x208u+16u*i,0x10203000u+i);
    }
    wr(&b,3,0x350u,checksum(&b));
    CHECK(checksum(&b) == rd(&b,1,0x350u));
    for (i=0;i<21u;++i) {
        CHECK(rd(&b,1,0x200u+16u*i) == 0x41424300u+i);
        CHECK(rd(&b,1,0x208u+16u*i) == 0x10203000u+i);
    }
    wr(&b,3,0,0x89abcdefu);
    CHECK(rd(&b,0,0) == 0x89abu && rd(&b,0,4) == 0xcdefu);
    wr(&b,2,2,0x12345678u);
    CHECK(rd(&b,1,0) == 0x895678efu);
    wr(&b,3,0x3f8,0x01234567u); CHECK(rd(&b,1,0x3f8) == 0x01234567u);
    wr(&b,2,0x3fc,0x89abu); CHECK(rd(&b,0,0x3fc) == 0x89abu);
    CHECK(b.stats[0] == 0x1a && b.stats[1] == 1);
}
static void bounds_and_atomicity(void)
{
    TwcNativeBackup b, before; unsigned i; unsigned char w[0x300] = {0};
    static const struct { unsigned mode, address, error; } cases[] = {
      {4,TWC_BACKUP_GAME_BASE,TWC_BACKUP_BAD_MODE},
      {0,TWC_BACKUP_GAME_BASE-2,TWC_BACKUP_BAD_ADDRESS},
      {2,TWC_BACKUP_GAME_BASE+1,TWC_BACKUP_BAD_ADDRESS},
      {3,TWC_BACKUP_GAME_BASE+0x3fa,TWC_BACKUP_BAD_ADDRESS},
      {2,TWC_BACKUP_GAME_BASE+0x3fe,TWC_BACKUP_BAD_ADDRESS},
      {1,TWC_BACKUP_GAME_BASE+0x400,TWC_BACKUP_BAD_ADDRESS},
      {3,TWC_BACKUP_STATS_BASE+0x3a,TWC_BACKUP_BAD_ADDRESS},
      {1,0xffffffffu,TWC_BACKUP_BAD_ADDRESS},
      {1,0x20180000u,TWC_BACKUP_BAD_ADDRESS},
      {1,0x20181000u,TWC_BACKUP_BAD_ADDRESS}
    };
    CHECK(twc_backup_init(&b,w)==0);
    for (i=0;i<sizeof(cases)/sizeof(cases[0]);++i) {
        before=b;
        CHECK(twc_backup_access(&b,cases[i].mode,cases[i].address,0xdeadbeefu)==0);
        CHECK(b.last_error==cases[i].error);
        CHECK(memcmp(b.game,before.game,512)==0 && memcmp(b.stats,before.stats,32)==0);
        CHECK(b.elapsed_total==before.elapsed_total);
    }
    wr(&b,3,0,0x11223344u); /* last_error clears after an earlier failure */
    w[0x50]=1; before=b;
    CHECK(twc_backup_reset_stats(&b,w)==-(int)TWC_BACKUP_BAD_SLOT);
    CHECK(memcmp(b.stats,before.stats,32)==0 && memcmp(b.game,before.game,512)==0);
    w[0x50]=0; w[0xb8]=0x1a; w[0xb9]=1;
    memset(b.stats,0xa5,32); b.elapsed_total=99;
    CHECK(twc_backup_reset_stats(&b,w)==0);
    CHECK(rd(&b,1,0)==0x11223344u && b.elapsed_total==99u);
    CHECK(b.stats[0]==0x1a && b.stats[1]==1);
    for(i=2;i<32;++i) CHECK(b.stats[i]==0);
}
static void timing(void)
{
    TwcNativeBackup b, before; unsigned char w[0x300]={0}, oldw[0x300];
    CHECK(twc_backup_init(&b,w)==0);
    CHECK(twc_backup_timing(&b,w,0,100)==0 && w[0x53]==1);
    CHECK(twc_backup_timing(&b,w,1,145)==0);
    CHECK(b.elapsed_total==45u && stat(&b,22)==45u);
    CHECK(twc_backup_timing(&b,w,0x10,200)==0);
    CHECK(twc_backup_timing(&b,w,0x11,220)==0);
    CHECK(twc_backup_timing(&b,w,0x20,250)==0);
    CHECK(stat(&b,18)==50u && stat(&b,10)==50u && stat(&b,14)==50u);
    CHECK(twc_backup_timing(&b,w,0x21,240)==0);
    CHECK(stat(&b,18)==70u && stat(&b,10)==50u && stat(&b,14)==20u);
    CHECK(twc_backup_timing(&b,w,0x10,0xfffffff0u)==0);
    CHECK(twc_backup_timing(&b,w,0x20,0x10u)==0);
    CHECK(stat(&b,18)==102u); /* modulo32-bit clock subtraction */
    twc_backup_record_start(&b,0); twc_backup_record_start(&b,1);
    CHECK(stat(&b,2)==2u && stat(&b,6)==1u);
    CHECK(twc_backup_access(&b,3,TWC_BACKUP_STATS_BASE+4u,0xffffffffu)==0);
    twc_backup_record_start(&b,0); CHECK(stat(&b,2)==0xffffffffu);
    before=b; memcpy(oldw,w,sizeof(w));
    CHECK(twc_backup_timing(&b,w,0x12,300)==-(int)TWC_BACKUP_BAD_COMMAND);
    CHECK(memcmp(b.stats,before.stats,32)==0 && b.elapsed_total==before.elapsed_total);
    CHECK(memcmp(w,oldw,sizeof(w))==0);
    CHECK(twc_backup_timing(&b,w,0,0)==0);
    b.elapsed_total=0xfffffff0u;
    CHECK(twc_backup_timing(&b,w,1,32)==0 && b.elapsed_total==0xffffffffu);
    CHECK(twc_backup_timing(&b,w,0,0)==0);
    b.elapsed_total=0x70000000u;
    CHECK(twc_backup_timing(&b,w,1,0x90000001u)==0 && b.elapsed_total==1u);
    /* Last case verifies the actual BIOS signed-boundary rule, not a more
       general saturating-add algorithm that would differ on huge deltas. */
}
int main(void)
{
    startup_and_layout(); bounds_and_atomicity(); timing();
    printf("{\"assertions\":%u,\"scenario_groups\":3,\"state_bytes\":%u,\"passed\":true}\n",
           checks,(unsigned)sizeof(TwcNativeBackup));
    return 0;
}
