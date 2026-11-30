/* Independent boundary/payload tests for isolated cap experiments. Host only. */
#include "twc_cd_internal.h"
#include <stdio.h>
#include <string.h>

static twc_cd_u32 output[3 * 200 * 512 + 8];
static unsigned checks, failures, transfers, max_batch, fail_transfer;
static twc_cd_u32 previous_end;

static void check(int ok, const char *name)
{
    ++checks;
    if (!ok) { ++failures; printf("FAIL %s\n", name); }
}

static unsigned char value_at(twc_cd_u32 lba, twc_cd_u32 byte)
{
    return (unsigned char)(lba * 131u + byte * 29u + (byte >> 8));
}

int twc_cd_hw_read_sectors(twc_cd_u32 lba, twc_cd_u32 n, twc_cd_u32 *dst)
{
    twc_cd_u32 s, b;
    unsigned char *p = (unsigned char *)dst;
    ++transfers;
    check(n > 0 && n <= TWC_CD_BATCH_SECTORS, "transport cap and nonzero preserved");
    check(lba <= TWC_CD_MAX_LBA && n - 1 <= TWC_CD_MAX_LBA - lba, "transport LBA span preserved");
    if (transfers > 1) check(lba == previous_end, "consecutive transfer LBAs");
    if (transfers == fail_transfer) return twc_cd_fail(0xe11u);
    previous_end = lba + n;
    if (n > max_batch) max_batch = n;
    for (s = 0; s < n; ++s)
        for (b = 0; b < 2048; ++b) p[s * 2048 + b] = value_at(lba + s, b);
    twc_cd_status.sectors_read += n;
    twc_cd_status.fifo_bytes += n * 2048;
    ++twc_cd_status.batches;
    return 0;
}

#if TWC_CONSOLE_MODE
int twc_cd_hw_read_sectors_exact(twc_cd_u32 lba, twc_cd_u32 n, twc_cd_u32 *dst, twc_cd_u32 copied)
{
    unsigned i;
    unsigned char *p = (unsigned char *)dst;
    ++transfers;
    check(n > 0 && n <= TWC_CD_BATCH_SECTORS, "exact transport cap");
    check(copied && !(copied & 3) && (copied+2047)/2048 == n, "exact copy range");
    if (transfers > 1) check(lba == previous_end, "exact consecutive LBAs");
    if (transfers == fail_transfer) return twc_cd_fail(0xe11u);
    previous_end = lba+n;
    if (n > max_batch) max_batch = n;
    for (i = 0; i < copied; ++i) p[i] = value_at(lba+i/2048, i%2048);
    twc_cd_status.sectors_read += n;
    twc_cd_status.fifo_bytes += n*2048;
    ++twc_cd_status.batches;
    return 0;
}
#endif

static void reset(void)
{
    memset(&twc_cd_status, 0, sizeof(twc_cd_status));
    memset(output, 0xee, sizeof(output));
    transfers = max_batch = fail_transfer = 0;
    previous_end = 0;
    twc_cd_reader_reset();
}

static void exact(unsigned sectors, unsigned tail)
{
    unsigned char *dst = (unsigned char *)output + 4;
    unsigned i, ok = 1, size = sectors * 2048 + tail;
    unsigned want_batches = (sectors + TWC_CD_BATCH_SECTORS - 1) / TWC_CD_BATCH_SECTORS + (tail != 0);
    unsigned largest = sectors;
#if TWC_CONSOLE_MODE
    if (!(tail & 3)) {
        want_batches = (size+TWC_CD_BATCH_SECTORS*2048-1)/(TWC_CD_BATCH_SECTORS*2048);
        largest += tail != 0;
    }
#endif
    reset();
    check(twc_cd_read_bytes(100, size, dst, size) == 0, "large exact read succeeds");
    for (i = 0; i < size; ++i)
        if (dst[i] != value_at(100 + i / 2048, i % 2048)) { ok = 0; break; }
    check(ok, "all payload bytes match across burst boundaries");
    check(dst[-1] == 0xee && dst[size] == 0xee, "destination guard bytes preserved");
    check(transfers == want_batches, "exact expected number of bursts and scratch tail");
    check(max_batch == (largest > TWC_CD_BATCH_SECTORS ? TWC_CD_BATCH_SECTORS : largest), "max burst cap observed");
    check(twc_cd_status.bytes_copied == size && twc_cd_status.fifo_bytes == (sectors + (tail != 0)) * 2048, "logical and FIFO byte accounting");
}

int main(void)
{
    unsigned char *dst = (unsigned char *)output + 4;
    unsigned k, i, ok, size;
    unsigned counts[] = {TWC_CD_BATCH_SECTORS - 1, TWC_CD_BATCH_SECTORS,
                         TWC_CD_BATCH_SECTORS + 1, 2 * TWC_CD_BATCH_SECTORS + 7};
    for (k = 0; k < sizeof(counts) / sizeof(counts[0]); ++k) {
        exact(counts[k], 0);
        exact(counts[k], 5);
        exact(counts[k], 4);
    }
    exact(27, 372); /* Actual 55,668-byte equipment payload, guards included. */
    reset();
    size = (TWC_CD_BATCH_SECTORS + 2) * 2048 + 7;
    fail_transfer = 2;
    check(twc_cd_read_bytes(100, size, dst, size) < 0 && twc_cd_status.code == 0xe11u, "failure at next burst propagates");
    check(twc_cd_status.bytes_copied == TWC_CD_BATCH_SECTORS * 2048 && dst[TWC_CD_BATCH_SECTORS * 2048] == 0xee, "failed burst is not copied/accounted");
    reset();
    size = TWC_CD_BATCH_SECTORS * 2048 + 9;
    check(twc_cd_read_at(100, size + 2045, 2045, dst + 1, size, size) == 0, "unaligned starting range succeeds");
    ok = 1;
    for (i = 0; i < size; ++i) {
        unsigned p = 2045 + i;
        if (dst[1+i] != value_at(100 + p / 2048, p % 2048)) { ok = 0; break; }
    }
    check(ok && dst[0] == 0xee && dst[1+size] == 0xee, "unaligned prefix, bursts and tail exact");
    reset();
    check(twc_cd_read_bytes(TWC_CD_MAX_LBA - TWC_CD_BATCH_SECTORS + 1, TWC_CD_BATCH_SECTORS * 2048 + 1, dst, sizeof(output) - 4) < 0 && twc_cd_status.code == TWC_CD_BAD_LBA && !transfers, "full LBA span prevalidated");
    reset();
    check(twc_cd_read_bytes(100, size, dst, size - 1) < 0 && twc_cd_status.code == TWC_CD_NO_CAPACITY && !transfers, "capacity failure before I/O");
    reset();
    check(twc_cd_read_bytes(100, 8, (void *)(~(twc_cd_uptr)0 - 2), 8) < 0 && twc_cd_status.code == TWC_CD_BAD_DESTINATION && !transfers, "destination wrap before I/O");
    reset();
    check(twc_cd_read_bytes(100, 8, twc_cd_scratch + 4, 8) < 0 && twc_cd_status.code == TWC_CD_BAD_DESTINATION && !transfers, "scratch overlap before I/O");
    printf("cap=%u: %u checks, %u failures (host reader model)\n", TWC_CD_BATCH_SECTORS, checks, failures);
    return failures != 0;
}
