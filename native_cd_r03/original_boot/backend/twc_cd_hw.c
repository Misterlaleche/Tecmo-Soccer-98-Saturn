/* Derived from romjapan/saroo-stv runtime/cd_io.c, commit511b601aa40937c49671a27eb7eef3ab28e96ab7.
 * Copyright (c)2026 romjapan. MIT license retained in upstream/LICENSE.
 * Adaptation: explicit status/counters, private reader-owned scratch, no callbacks.
 */
#include "twc_cd_internal.h"
#include "twc_cd_io.h"
#define HIRQ R16(0x25890008)
#define CR1 R16(0x25890018)
#define CR2 R16(0x2589001c)
#define CR3 R16(0x25890020)
#define CR4 R16(0x25890024)
#define CMOK 1u
#define DRDY 2u
#define CSCT 4u
#define PEND 0x10u
#define ESEL 0x40u
#define EHST 0x80u

static twc_cd_u16 last_r4;

static int hw_error(twc_cd_u32 code)
{
    twc_cd_status.hirq = HIRQ;
    twc_cd_status.response = CR1;
    return twc_cd_fail(code);
}

static int wait_flag(twc_cd_u16 flag, twc_cd_u32 code)
{
    twc_cd_u32 i;
    for (i = 0; i < WAIT_LIMIT; ++i)
        if ((HIRQ & flag) == flag) return 0;
    return hw_error(code);
}

static int command(twc_cd_u16 a, twc_cd_u16 b, twc_cd_u16 c,
                    twc_cd_u16 d, twc_cd_u16 end)
{
    twc_cd_u16 status, r2, r3;
    twc_cd_u32 saved_sr;
    twc_cd_status.last_command = a;
    if (wait_flag(CMOK, 0x10000u | a)) return -1;
    if (end && wait_flag(end, 0x20000u | a)) return -1;
    /* ST-162 section3.2: protect the command/response registers from IRQ
     * interruption. Long sector, DRDY and completion waits remain unmasked.
     * This driver is the sole CD-command owner after the Jo handoff.
     */
    saved_sr = IRQ_LOCK();
    W16(0x25890008, ~(CMOK | end));
    ++twc_cd_status.commands;
    W16(0x25890018, a); W16(0x2589001c, b);
    W16(0x25890020, c); W16(0x25890024, d);
    if (wait_flag(CMOK, 0x30000u | a)) {
        IRQ_RESTORE(saved_sr);
        return -1;
    }
    twc_cd_status.hirq = HIRQ;
    twc_cd_status.response = CR1;
    status = (twc_cd_u16)(twc_cd_status.response >> 8);
    r2 = CR2; r3 = CR3; last_r4 = CR4;
    (void)r2; (void)r3;
    IRQ_RESTORE(saved_sr);
    if (status == 0xff || (status & 0x80)) return hw_error(0x40000u | a);
    return end ? wait_flag(end, 0x50000u | a) : 0;
}

#if TWC_CONSOLE_MODE
int twc_cd_hw_read_sectors_exact(twc_cd_u32 lba, twc_cd_u32 n, twc_cd_u32 *dst, twc_cd_u32 copy_bytes)
#else
int twc_cd_hw_read_sectors(twc_cd_u32 lba, twc_cd_u32 n, twc_cd_u32 *dst)
#endif
{
    twc_cd_u32 fad, i, polls;
    twc_cd_status.last_lba = lba;
    if (lba > TWC_CD_MAX_LBA || !n || n > TWC_CD_BATCH_SECTORS
        || n - 1 > TWC_CD_MAX_LBA - lba) return twc_cd_fail(TWC_CD_BAD_LBA);
#if TWC_CONSOLE_MODE
    if (!dst || ((twc_cd_uptr)dst & 3) || !copy_bytes || (copy_bytes & 3)
        || copy_bytes > n*2048 || copy_bytes <= (n-1)*2048)
        return twc_cd_fail(TWC_CD_BAD_ARGUMENT);
#endif
    fad = lba + 150;
    /* Reset only data in ALL partitions (selector-reset bit 2). The runtime
     * exclusively owns the CD block; no retained stream may share its pool.
     * Keep filter/connector settings, and reclaim any data left by Jo before
     * admitting a burst larger than the former 32-sector software limit. */
    if (command(0x4804, 0, 0, 0, ESEL)) return -1;
    W16(0x25890008, ~(CSCT | PEND));
    if (command((twc_cd_u16)(0x1080 | (fad >> 16)), (twc_cd_u16)fad,
                0x0080, (twc_cd_u16)n, 0)) return -1;
    for (polls = 0;; ++polls) {
        /* CSCT is sticky and can also mean a discarded sector. Query only
         * after an event, and clear BEFORE the query: a final arrival during
         * the response must survive for the next iteration. The returned
         * count, not the event alone, authorizes the FIFO transfer.
         * This gates queries by CD progress instead of display frames and
         * avoids continuous command polling (ST-162 section3.2).
         */
        if (wait_flag(CSCT, 0x64000u | last_r4)) return -1;
        W16(0x25890008, ~CSCT);
        if (command(0x5100, 0, 0, 0, 0)) return -1;
        if (last_r4 >= n) break;
        if (polls >= 1200) return hw_error(0x64000u | last_r4);
    }
    if (last_r4 != n) return hw_error(0x62000u | last_r4);
    W16(0x25890008, ~DRDY);
    if (command(0x6300, 0, 0, (twc_cd_u16)n, 0)
        || wait_flag(DRDY, 0x70000)) return -1;
    W16(0x25890008, ~DRDY);
#if TWC_CONSOLE_MODE
    for (i = 0; i < copy_bytes/4; ++i) dst[i] = R32(0x25818000);
    /* Consume sector padding before DataEnd without touching the destination. */
    for (; i < n * 512; ++i) (void)R32(0x25818000);
#else
    for (i = 0; i < n * 512; ++i) dst[i] = R32(0x25818000);
#endif
    twc_cd_status.sectors_read += n;
    twc_cd_status.fifo_bytes += n << 11;
    ++twc_cd_status.batches;
    W16(0x25890008, ~EHST);
    if (command(0x0600, 0, 0, 0, 0) || wait_flag(EHST, 0x80000)) return -1;
    return 0;
}

#if TWC_CONSOLE_MODE
int twc_cd_hw_read_sectors(twc_cd_u32 lba, twc_cd_u32 n, twc_cd_u32 *dst)
{
    return twc_cd_hw_read_sectors_exact(lba, n, dst, n*2048);
}
#endif

int twc_cd_init(void)
{
    twc_cd_u32 i;
    volatile twc_cd_u8 *status_bytes = (volatile twc_cd_u8 *)&twc_cd_status;
    /* Volatile byte stores prevent an implicit target-libc memset call. */
    for (i = 0; i < sizeof(twc_cd_status); ++i) status_bytes[i] = 0;
    twc_cd_reader_reset();
    last_r4 = 0;
    if (command(0x3000, 0, 0, 0, ESEL)
        || command(0x4400, 0, 0, 0, ESEL)
        || command(0x4603, 0x00ff, 0, 0, ESEL)
        || command(0x6000, 0, 0, 0, ESEL)) return -1;
    return 0;
}
