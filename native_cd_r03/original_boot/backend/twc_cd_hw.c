/* Derived from romjapan/saroo-stv runtime/cd_io.c, commit511b601aa40937c49671a27eb7eef3ab28e96ab7.
 * Copyright (c)2026 romjapan. MIT license retained in upstream/LICENSE.
 * Adaptation: explicit status/counters, private reader-owned scratch, no callbacks.
 */
#include "twc_cd_internal.h"
#define R16(a) (*(volatile twc_cd_u16 *)(a))
#define R32(a) (*(volatile twc_cd_u32 *)(a))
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
#define WAIT_LIMIT 12000000u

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

static int pace(void)
{
    twc_cd_u32 i, line;
    const twc_cd_u16 mode = R16(0x25f80000);
    if (!(mode & 0x8000)) {
        /* Original driver spaces display-off commands by313 HBlank periods.
         * Its supported display-off modes are ordinary320/352 horizontal modes.
         */
        if ((mode & 7) > 1) return hw_error(0x903);
        for (line = 0; line < 313; ++line) {
            for (i = 0; i < WAIT_LIMIT && (R16(0x25f80004) & 4); ++i) {}
            if (i == WAIT_LIMIT) return hw_error(0x904);
            for (i = 0; i < WAIT_LIMIT && !(R16(0x25f80004) & 4); ++i) {}
            if (i == WAIT_LIMIT) return hw_error(0x905);
        }
        ++twc_cd_status.display_off_paces;
        return 0;
    }
    for (i = 0; i < WAIT_LIMIT && (R16(0x25f80004) & 8); ++i) {}
    if (i == WAIT_LIMIT) return hw_error(0x901);
    for (i = 0; i < WAIT_LIMIT && !(R16(0x25f80004) & 8); ++i) {}
    return i == WAIT_LIMIT ? hw_error(0x902) : 0;
}

static int command(twc_cd_u16 a, twc_cd_u16 b, twc_cd_u16 c,
                    twc_cd_u16 d, twc_cd_u16 end)
{
    twc_cd_u16 status, r2, r3;
    twc_cd_status.last_command = a;
    if (pace() || wait_flag(CMOK, 0x10000u | a)) return -1;
    if (end && wait_flag(end, 0x20000u | a)) return -1;
    HIRQ = (twc_cd_u16)~(CMOK | end);
    ++twc_cd_status.commands;
    CR1 = a; CR2 = b; CR3 = c; CR4 = d;
    if (wait_flag(CMOK, 0x30000u | a)) return -1;
    twc_cd_status.hirq = HIRQ;
    twc_cd_status.response = CR1;
    status = (twc_cd_u16)(twc_cd_status.response >> 8);
    r2 = CR2; r3 = CR3; last_r4 = CR4;
    (void)r2; (void)r3;
    if (status == 0xff || (status & 0x80)) return hw_error(0x40000u | a);
    return end ? wait_flag(end, 0x50000u | a) : 0;
}

int twc_cd_hw_read_sectors(twc_cd_u32 lba, twc_cd_u32 n, twc_cd_u32 *dst)
{
    twc_cd_u32 fad, i, polls;
    twc_cd_status.last_lba = lba;
    if (lba > TWC_CD_MAX_LBA || !n || n > TWC_CD_BATCH_SECTORS
        || n - 1 > TWC_CD_MAX_LBA - lba) return twc_cd_fail(TWC_CD_BAD_LBA);
    fad = lba + 150;
    if (command(0x4800, 0, 0, 0, ESEL)) return -1;
    HIRQ = (twc_cd_u16)~(CSCT | PEND);
    if (command((twc_cd_u16)(0x1080 | (fad >> 16)), (twc_cd_u16)fad,
                0x0080, (twc_cd_u16)n, 0)) return -1;
    for (polls = 0;; ++polls) {
        if (command(0x5100, 0, 0, 0, 0)) return -1;
        if (last_r4 >= n) break;
        if (polls >= 1200) return hw_error(0x64000u | last_r4);
    }
    if (last_r4 != n) return hw_error(0x62000u | last_r4);
    if (command(0x6300, 0, 0, (twc_cd_u16)n, 0)
        || wait_flag(DRDY, 0x70000)) return -1;
    HIRQ = (twc_cd_u16)~DRDY;
    for (i = 0; i < n * 512; ++i) dst[i] = R32(0x25818000);
    twc_cd_status.sectors_read += n;
    twc_cd_status.fifo_bytes += n << 11;
    ++twc_cd_status.batches;
    if (command(0x0600, 0, 0, 0, 0) || wait_flag(EHST, 0x80000)) return -1;
    return 0;
}

int twc_cd_init(void)
{
    twc_cd_u32 i;
    volatile twc_cd_u8 *status_bytes = (volatile twc_cd_u8 *)&twc_cd_status;
    /* Volatile byte stores prevent an implicit target-libc memset call. */
    for (i = 0; i < sizeof(twc_cd_status); ++i) status_bytes[i] = 0;
    last_r4 = 0;
    if (command(0x3000, 0, 0, 0, ESEL)
        || command(0x4400, 0, 0, 0, ESEL)
        || command(0x4603, 0x00ff, 0, 0, ESEL)
        || command(0x6000, 0, 0, 0, ESEL)) return -1;
    return 0;
}
