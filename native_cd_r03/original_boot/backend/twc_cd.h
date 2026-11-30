#ifndef TWC_CD_H
#define TWC_CD_H

typedef unsigned char twc_cd_u8;
typedef unsigned short twc_cd_u16;
typedef unsigned int twc_cd_u32;

#define TWC_CD_SECTOR_BYTES 2048u
/* ST-162 sections5.3.2/8.2.6: the CD block shares200 buffer sectors. Our
 * exclusive reader clears all partitions before each finite PLAY.128 leaves
 *72 sectors of headroom and reads205/228-sector banks in two bursts. The
 *2048-byte host scratch and exact destination-write bounds do not change. */
#define TWC_CD_BATCH_SECTORS 128u
#define TWC_CD_MAX_LBA (0xffffffu - 150u)
#define TWC_CD_MAX_INDEX_ENTRIES 234u

enum {
    TWC_CD_OK = 0,
    TWC_CD_BAD_NAME = 0xa00,
    TWC_CD_BAD_PVD = 0xa01,
    TWC_CD_BAD_ROOT = 0xa02,
    TWC_CD_BAD_DIRECTORY = 0xa03,
    TWC_CD_NOT_FOUND = 0xa04,
    TWC_CD_UNSUPPORTED_FILE = 0xa05,
    TWC_CD_BAD_ARGUMENT = 0xc00,
    TWC_CD_BAD_RANGE = 0xc01,
    TWC_CD_BAD_LBA = 0xc02,
    TWC_CD_NO_CAPACITY = 0xc03,
    TWC_CD_BAD_DESTINATION = 0xc04
};

typedef struct { twc_cd_u32 lba, size; } TwcCdFile;
/* Console compression profile: ISO version2 denotes a TWZ1 asset.
 * Only find_root sets this bit; callers must clear it before any physical I/O. */
#define TWC_CD_FILE_PACKED 0x80000000u
typedef struct { char name[12]; twc_cd_u32 lba, size; } TwcCdIndexEntry;
typedef struct {
    twc_cd_u32 code, last_lba, hirq, response;
    twc_cd_u32 commands, sectors_read, batches, fifo_bytes;
    twc_cd_u32 bytes_copied, display_off_paces, read_calls, last_command;
    twc_cd_u32 requested_bytes, capacity;
} TwcCdReport;

extern TwcCdReport twc_cd_status;

/* Takes exclusive control of the initialized Saturn CD block's selector path.
 * No Jo, BIOS call, allocator, interrupt handler, SAROO or libc dependency.
 * Call after the last SDK CD operation; do not mix this backend with SDK reads.
 * A data disc must already be authenticated/ready by the normal Saturn boot.
 */
int twc_cd_init(void);

/* Exact byte copies, no NUL terminator. Zero-byte requests perform no I/O.
 * Capacity/range/LBA/destination overflow checks precede the first read/write.
 * The caller must preserve this component's code/data and private scratch.
 */
int twc_cd_read_bytes(twc_cd_u32 lba, twc_cd_u32 file_length,
                      void *destination, twc_cd_u32 capacity);
int twc_cd_read_at(twc_cd_u32 lba, twc_cd_u32 file_length,
                   twc_cd_u32 offset, void *destination,
                   twc_cd_u32 bytes, twc_cd_u32 capacity);

/* Root-only ISO9660 lookup, case-sensitive input, at most 12 bytes.
 * Handles ordinary NAME.EXT;1 names and exact unsuffixed names.
 * One 2048-byte buffer; no resident filename/LBA table required.
 */
int twc_cd_find_root(const char *name, TwcCdFile *file);

/* Console selector cache keys: exact TEXTM0..18 / TEXHM0..18 names only.
 * Returns 1..38, or zero for every other input; performs no I/O. */
unsigned twc_cd_kit_key(const char *name);

/* Optional small fixed-index lookup. No table is embedded by this component.
 * At most 234 entries, names are zero-padded or exactly 12 bytes.
 */
int twc_cd_find(const TwcCdIndexEntry *entries, twc_cd_u32 count,
                const char *name, TwcCdFile *file);

#endif
