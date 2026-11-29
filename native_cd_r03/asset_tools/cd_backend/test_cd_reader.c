/* Host transport fixtures exercise the production reader and ISO parser.
 * This does not simulate/validate CD-block command timing or Saturn hardware.
 */
#include "twc_cd_internal.h"
#include <stdio.h>
#include <string.h>

static twc_cd_u8 disc[256 * 2048];
static twc_cd_u32 output_words[36000];
static unsigned checks, failures, transfers, maximum_batch, fail_transfer;

int twc_cd_hw_read_sectors(twc_cd_u32 lba, twc_cd_u32 n, twc_cd_u32 *dst)
{
    ++transfers;
    if (n > maximum_batch) maximum_batch = n;
    if (transfers == fail_transfer) return twc_cd_fail(0xe11);
    if (lba >= 256 || !n || n > 32 || n > 256 - lba) return twc_cd_fail(0xe12);
    memcpy(dst, disc + lba * 2048, n * 2048);
    twc_cd_status.sectors_read += n;
    twc_cd_status.fifo_bytes += n * 2048;
    ++twc_cd_status.batches;
    return 0;
}

static void reset(void)
{
    memset(&twc_cd_status, 0, sizeof(twc_cd_status));
    memset(output_words, 0xee, sizeof(output_words));
    transfers = maximum_batch = fail_transfer = 0;
}

static void check(int condition, const char *name)
{
    ++checks;
    if (!condition) { ++failures; printf("FAIL %s\n", name); }
}

static void dual32(twc_cd_u8 *p, twc_cd_u32 value)
{
    unsigned i;
    for (i = 0; i < 4; ++i) { p[i] = (twc_cd_u8)(value >> (i * 8)); p[4+i] = (twc_cd_u8)(value >> ((3-i) * 8)); }
}

static void record(twc_cd_u8 *p, const char *name, unsigned lba, unsigned size)
{
    unsigned n = (unsigned)strlen(name), bytes = 33 + n + ((n & 1) == 0);
    memset(p, 0, bytes);
    p[0] = (twc_cd_u8)bytes;
    dual32(p + 2, lba); dual32(p + 10, size);
    p[28] = p[31] = 1;
    p[32] = (twc_cd_u8)n;
    memcpy(p + 33, name, n);
}

static void iso_fixture(void)
{
    twc_cd_u8 *pvd = disc + 16 * 2048;
    memset(pvd, 0, 2048);
    pvd[0] = 1; memcpy(pvd + 1, "CD001", 5); pvd[6] = 1;
    pvd[156] = 34; pvd[181] = 2;
    dual32(pvd + 158, 20); dual32(pvd + 166, 4096);
    memset(disc + 20 * 2048, 0, 4096);
    record(disc + 20 * 2048, "FIRST.BIN;1", 90, 7);
    record(disc + 21 * 2048, "TECMO.DAT;1", 100, 56980);
    /* Directory records are contiguous; place the second immediately after first. */
    record(disc + 21 * 2048 + disc[21 * 2048], "T_FLAG00.BIN;1", 130, 38932);
}

int main(void)
{
    twc_cd_u8 *dst = (twc_cd_u8 *)output_words + 4;
    TwcCdFile file = {0,0};
    TwcCdIndexEntry index[2] = {{"TECMO.DAT",100,56980},{"T_FLAG00.BIN",130,38932}};
    unsigned i;
    for (i = 0; i < sizeof(disc); ++i) disc[i] = (twc_cd_u8)((i * 29u + i / 257u) & 255u);
    reset(); check(twc_cd_read_bytes(0,0,0,0)==0 && !transfers,"zero read has no I/O");
    reset(); check(twc_cd_read_bytes(100,1,0,1)<0 && twc_cd_status.code==TWC_CD_BAD_ARGUMENT && !transfers,"null nonempty rejected");
    reset(); check(twc_cd_read_bytes(100,9,dst,8)<0 && twc_cd_status.code==TWC_CD_NO_CAPACITY && !transfers && dst[0]==0xee,"capacity rejected before I/O/write");
    reset(); check(twc_cd_read_at(100,10,11,dst,0,0)<0 && !transfers,"offset beyond EOF rejected");
    reset(); check(twc_cd_read_at(100,10,9,dst,2,2)<0 && !transfers,"range beyond EOF rejected");
    reset(); check(twc_cd_read_bytes(TWC_CD_MAX_LBA,2049,dst,2049)<0 && twc_cd_status.code==TWC_CD_BAD_LBA && !transfers,"whole LBA span validated before I/O");
    reset(); check(twc_cd_read_bytes(100,4,(void *)(~(twc_cd_uptr)0-2),4)<0 && twc_cd_status.code==TWC_CD_BAD_DESTINATION && !transfers,"destination wrap rejected");
    reset(); check(twc_cd_read_bytes(100,8,twc_cd_scratch+4,8)<0 && twc_cd_status.code==TWC_CD_BAD_DESTINATION && !transfers,"private scratch overlap rejected");
    reset(); check(twc_cd_read_bytes(100,4099,dst,4099)==0 && !memcmp(dst,disc+100*2048,4099) && dst[-1]==0xee && dst[4099]==0xee,"exact short final sector preserves guards");
    check(twc_cd_status.bytes_copied==4099 && twc_cd_status.fifo_bytes==6144,"logical bytes distinct from FIFO bytes");
    reset(); check(twc_cd_read_at(100,6000,2040,dst+1,2100,2100)==0 && !memcmp(dst+1,disc+100*2048+2040,2100) && dst[0]==0xee && dst[2101]==0xee,"unaligned cross-sector request exact");
    reset(); check(twc_cd_read_bytes(100,67*2048+5,dst,67*2048+5)==0 && !memcmp(dst,disc+100*2048,67*2048+5) && maximum_batch==32 && transfers==4,"large request bounded to32-sector batches");
    reset(); fail_transfer=2; check(twc_cd_read_bytes(100,4099,dst,4099)<0 && twc_cd_status.code==0xe11 && twc_cd_status.bytes_copied==4096 && dst[4096]==0xee,"transport failure surfaces without copying unread tail");
    reset(); iso_fixture(); check(twc_cd_find_root("TECMO.DAT",&file)==0 && file.lba==100 && file.size==56980,"ISO ;1 lookup across root padding");
    reset(); check(twc_cd_find_root("T_FLAG00.BIN",&file)==0 && file.lba==130 && file.size==38932,"12-byte filename lookup");
    reset(); check(twc_cd_find_root("tecmO.DAT",&file)<0 && twc_cd_status.code==TWC_CD_NOT_FOUND,"ISO names remain case-sensitive");
    reset(); check(twc_cd_find_root("MISSING.BIN",&file)<0 && twc_cd_status.code==TWC_CD_NOT_FOUND,"missing ISO filename bounded return");
    reset(); iso_fixture(); disc[16*2048+162]^=1; check(twc_cd_find_root("TECMO.DAT",&file)<0 && twc_cd_status.code==TWC_CD_BAD_ROOT,"inconsistent root endianness rejected");
    reset(); iso_fixture(); disc[21*2048]=33; check(twc_cd_find_root("TECMO.DAT",&file)<0 && twc_cd_status.code==TWC_CD_BAD_DIRECTORY,"short directory record rejected");
    reset(); iso_fixture(); disc[21*2048+25]=0x80; check(twc_cd_find_root("TECMO.DAT",&file)<0 && twc_cd_status.code==TWC_CD_UNSUPPORTED_FILE,"multi-extent file rejected");
    reset(); iso_fixture(); disc[21*2048+26]=1; check(twc_cd_find_root("TECMO.DAT",&file)<0 && twc_cd_status.code==TWC_CD_UNSUPPORTED_FILE,"interleaved file rejected");
    reset(); iso_fixture(); disc[21*2048+1]=1; check(twc_cd_find_root("TECMO.DAT",&file)<0 && twc_cd_status.code==TWC_CD_UNSUPPORTED_FILE,"extended-attribute extent rejected");
    reset(); check(twc_cd_find(index,2,"T_FLAG00.BIN",&file)==0 && file.lba==130 && !transfers,"optional fixed index needs no I/O");
    reset(); check(twc_cd_find(index,235,"TECMO.DAT",&file)<0 && !transfers,"oversize index rejected");
    printf("%u checks, %u failures\n",checks,failures);
    return failures != 0;
}
