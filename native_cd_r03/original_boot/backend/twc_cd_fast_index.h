#ifndef TWC_CD_FAST_INDEX_H
#define TWC_CD_FAST_INDEX_H
/* Exact names only. Extents are published after one complete validated scan.
 * Low14 bits: LBA+1. High18: bytes/4. Zero means absent; all-ones falls back.
 * The additional VS/audio entries remove the former post-selection misses. */
static const char fast_names[][12] = {
    "PROGRAM.BIN", "CONSOLE.BIN", "MSG_OUT.DAT", "SG_DRV.DAT",
    "SE_06.BIN", "SE_06.SEQ", "CEL_OUT.DAT", "TEXGM.DAT",
    "MOTION.DAT", "CUP_CEL.DAT", "POL_CUP.DAT", "CEL_VIEW.DAT",
    "MSG_VIEW.DAT", "FIELD6.DAT", "MSG_IN.DAT", "TEXSTDM1.DAT",
    "STDM1.DAT", "CEL_VS.DAT", "MSG_VS.DAT", "SE_00.BIN",
    "SE_00.SEQ", "SE_03.BIN", "SE_03.SEQ"
};
static const struct { char stem[6]; twc_cd_u8 count, base; } fast_families[] = {
    {"TEXTM", 19, 23}, {"TEXHM", 19, 42}, {"BG_TM", 19, 61},
    {"SORA", 5, 80}, {"TEXGK", 3, 85}
};
#define TWC_CD_FAST_COUNT 88u
static twc_cd_u32 fast_extents[TWC_CD_FAST_COUNT];
static twc_cd_u32 fast_ready;
#if TWC_CONSOLE_CD_COMPRESSION
/* Constant byte masks avoid SH2's variable-shift libgcc helper. */
static const twc_cd_u8 fast_bit[8] = {1,2,4,8,16,32,64,128};
static twc_cd_u8 fast_encoded[(TWC_CD_FAST_COUNT+7)/8];
#endif

static int fast_slot(const char *name, twc_cd_u32 n)
{
    twc_cd_u32 i, j;
    for (i = 0; i < sizeof(fast_names)/sizeof(fast_names[0]); ++i) {
        for (j = 0; j < n && name[j] == fast_names[i][j]; ++j) {}
        if (j == n && (n == 12 || !fast_names[i][n])) return (int)i;
    }
    for (i = 0; i < sizeof(fast_families)/sizeof(fast_families[0]); ++i) {
        twc_cd_u32 digits, value, start;
        for (j = 0; j < 6 && fast_families[i].stem[j]
             && j < n && name[j] == fast_families[i].stem[j]; ++j) {}
        if (j == 6 || fast_families[i].stem[j]) continue;
        start = j;
        value = 0;
        while (j < n && name[j] >= '0' && name[j] <= '9' && j-start < 2)
            value = value*10 + (twc_cd_u32)(name[j++]-'0');
        digits = j-start;
        if (!digits || value >= fast_families[i].count || n-j != 4) continue;
        if (i == 2) {
            if (digits != 2 || name[j] != '.' || name[j+1] != 'B'
                || name[j+2] != 'I' || name[j+3] != 'N') continue;
        } else {
            if ((digits == 2 && name[start] == '0') || name[j] != '.'
                || name[j+1] != 'D' || name[j+2] != 'A' || name[j+3] != 'T') continue;
        }
        return (int)(fast_families[i].base + value);
    }
    return -1;
}

static twc_cd_u32 fast_pack(twc_cd_u32 lba, twc_cd_u32 bytes)
{
    twc_cd_u32 packed;
    if (lba >= 16383 || bytes > 1048572 || (bytes & 3)) return ~0u;
    packed = (bytes << 12) | (lba+1);
    return packed == ~0u ? ~0u : packed;
}
#endif
