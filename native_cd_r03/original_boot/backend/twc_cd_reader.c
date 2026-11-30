/* MIT-derived ISO/read logic; see upstream/LICENSE and README.md. */
#include "twc_cd_internal.h"

TwcCdReport twc_cd_status;
#if TWC_CONSOLE_MODE
twc_cd_u8 twc_cd_scratch[TWC_CD_SECTOR_BYTES] __attribute__((section(".cd_scratch"), aligned(4)));
#include "twc_cd_fast_index.h"
#else
twc_cd_u8 twc_cd_scratch[TWC_CD_SECTOR_BYTES] __attribute__((aligned(4)));
#endif
static twc_cd_u32 cached_root, cached_bytes;
/* Eight scan-start hints, not cached directory data or file extents.
 * The validated root has at most 32 sectors, so each relative index fits a byte. */
static union { twc_cd_u32 words[2]; twc_cd_u8 sectors[8]; } root_hints;
typedef char cd_type_check[(sizeof(twc_cd_u32) == 4 && sizeof(twc_cd_u16) == 2
    && sizeof(TwcCdIndexEntry) == 20) ? 1 : -1];

void twc_cd_reader_reset(void)
{
    cached_root = cached_bytes = root_hints.words[0] = root_hints.words[1] = 0;
#if TWC_CONSOLE_MODE
    fast_ready = 0;
#endif
}

int twc_cd_fail(twc_cd_u32 code)
{
    twc_cd_status.code = code;
    return -1;
}

static int sector(twc_cd_u32 lba)
{
    if (lba > TWC_CD_MAX_LBA) return twc_cd_fail(TWC_CD_BAD_LBA);
    return twc_cd_hw_read_sectors(lba, 1, (twc_cd_u32 *)twc_cd_scratch);
}

static twc_cd_u32 le32(const twc_cd_u8 *p)
{
    return p[0] | ((twc_cd_u32)p[1] << 8)
         | ((twc_cd_u32)p[2] << 16) | ((twc_cd_u32)p[3] << 24);
}

static twc_cd_u32 be32(const twc_cd_u8 *p)
{
    return ((twc_cd_u32)p[0] << 24) | ((twc_cd_u32)p[1] << 16)
         | ((twc_cd_u32)p[2] << 8) | p[3];
}

static twc_cd_u32 name_size(const char *name)
{
    twc_cd_u32 n = 0;
    if (name) while (n < 12 && name[n]) ++n;
    return n;
}

#if TWC_CONSOLE_MODE
unsigned twc_cd_kit_key(const char *name)
{
    twc_cd_u32 n = name_size(name);
    int slot = n ? fast_slot(name, n) : -1;
    return slot >= 23 && slot < 61 ? (unsigned)slot - 22 : 0;
}
#endif

int twc_cd_read_at(twc_cd_u32 lba, twc_cd_u32 file_length,
                   twc_cd_u32 offset, void *destination,
                   twc_cd_u32 size, twc_cd_u32 capacity)
{
    twc_cd_u8 *dst = (twc_cd_u8 *)destination;
    const twc_cd_uptr address = (twc_cd_uptr)destination;
    const twc_cd_uptr scratch = (twc_cd_uptr)twc_cd_scratch;
    twc_cd_status.code = 0;
    twc_cd_status.last_lba = lba;
    twc_cd_status.requested_bytes = size;
    twc_cd_status.capacity = capacity;
    ++twc_cd_status.read_calls;
    if (offset > file_length || size > file_length - offset)
        return twc_cd_fail(TWC_CD_BAD_RANGE);
    if (size > capacity) return twc_cd_fail(TWC_CD_NO_CAPACITY);
    if (size && !destination) return twc_cd_fail(TWC_CD_BAD_ARGUMENT);
    if (size && address > ~(twc_cd_uptr)0 - size)
        return twc_cd_fail(TWC_CD_BAD_DESTINATION);
    if (size && address < scratch + TWC_CD_SECTOR_BYTES && address + size > scratch)
        return twc_cd_fail(TWC_CD_BAD_DESTINATION);
    if (size && (lba > TWC_CD_MAX_LBA
        || ((offset + size - 1) >> 11) > TWC_CD_MAX_LBA - lba))
        return twc_cd_fail(TWC_CD_BAD_LBA);
    while (size) {
        twc_cd_u32 within = offset & 2047, count = 2048 - within, i;
#if TWC_CONSOLE_MODE
        if (!within && !(size & 3) && !((twc_cd_uptr)dst & 3)) {
            twc_cd_u32 copied = size, n;
            if (copied > TWC_CD_BATCH_SECTORS * 2048) copied = TWC_CD_BATCH_SECTORS * 2048;
            n = (copied + 2047) >> 11;
            if (twc_cd_hw_read_sectors_exact(lba + (offset >> 11), n, (twc_cd_u32 *)dst, copied)) return -1;
            offset += copied; dst += copied; size -= copied;
            twc_cd_status.bytes_copied += copied;
        } else
#endif
        if (!within && size >= 2048 && !((twc_cd_uptr)dst & 3)) {
            twc_cd_u32 n = size >> 11;
            if (n > TWC_CD_BATCH_SECTORS) n = TWC_CD_BATCH_SECTORS;
            if (twc_cd_hw_read_sectors(lba + (offset >> 11), n, (twc_cd_u32 *)dst)) return -1;
            offset += n << 11; dst += n << 11; size -= n << 11;
            twc_cd_status.bytes_copied += n << 11;
        } else {
            if (count > size) count = size;
            if (sector(lba + (offset >> 11))) return -1;
            for (i = 0; i < count; ++i) dst[i] = twc_cd_scratch[within + i];
            offset += count; dst += count; size -= count;
            twc_cd_status.bytes_copied += count;
        }
    }
    return 0;
}

int twc_cd_read_bytes(twc_cd_u32 lba, twc_cd_u32 file_length,
                      void *destination, twc_cd_u32 capacity)
{
    return twc_cd_read_at(lba, file_length, 0, destination, file_length, capacity);
}

int twc_cd_find(const TwcCdIndexEntry *entries, twc_cd_u32 count,
                const char *name, TwcCdFile *file)
{
    twc_cd_u32 i, j, length = name_size(name);
    twc_cd_status.code = 0;
    if (!entries || !file || count > TWC_CD_MAX_INDEX_ENTRIES || !length)
        return twc_cd_fail(TWC_CD_BAD_NAME);
    for (i = 0; i < count; ++i) {
        for (j = 0; j < length && entries[i].name[j] == name[j]; ++j) {}
        if (j != length || (length < 12 && entries[i].name[length])) continue;
        file->lba = entries[i].lba;
        file->size = entries[i].size;
        return 0;
    }
    return twc_cd_fail(TWC_CD_NOT_FOUND);
}

int twc_cd_find_root(const char *name, TwcCdFile *file)
{
    twc_cd_u32 root = cached_root, bytes = cached_bytes, sectors, s, scan;
    const twc_cd_u32 n = name_size(name);
    twc_cd_u32 key;
#if TWC_CONSOLE_MODE
    int requested;
    twc_cd_u32 warming, found = 0;
#endif
    twc_cd_status.code = 0;
    if (!n || !file) return twc_cd_fail(TWC_CD_BAD_NAME);
#if TWC_CONSOLE_MODE
    requested = fast_slot(name, n);
    if (fast_ready && requested >= 0) {
        twc_cd_u32 packed = fast_extents[requested];
        if (!packed) return twc_cd_fail(TWC_CD_NOT_FOUND);
        if (packed != ~0u) {
            file->lba = (packed & 16383u)-1;
#if TWC_CONSOLE_CD_COMPRESSION
            if (fast_encoded[(unsigned)requested >> 3] & fast_bit[requested & 7])
                file->lba |= TWC_CD_FILE_PACKED;
#endif
            file->size = (packed >> 14) << 2;
            return 0;
        }
    }
    warming = !fast_ready;
    if (warming) for (s = 0; s < TWC_CD_FAST_COUNT; ++s) fast_extents[s] = 0;
#if TWC_CONSOLE_CD_COMPRESSION
    if (warming) for (s = 0; s < (TWC_CD_FAST_COUNT+7)/8; ++s) fast_encoded[s] = 0;
#endif
#endif
    if (!root) {
        if (sector(16)) return -1;
        if (twc_cd_scratch[0] != 1 || twc_cd_scratch[1] != 'C'
            || twc_cd_scratch[2] != 'D' || twc_cd_scratch[3] != '0'
            || twc_cd_scratch[4] != '0' || twc_cd_scratch[5] != '1'
            || twc_cd_scratch[6] != 1 || twc_cd_scratch[156] < 34
            || twc_cd_scratch[157] || !(twc_cd_scratch[181] & 2))
            return twc_cd_fail(TWC_CD_BAD_PVD);
        root = le32(twc_cd_scratch + 158);
        bytes = le32(twc_cd_scratch + 166);
        if (!root || !bytes || bytes > 65536 || root != be32(twc_cd_scratch + 162)
            || bytes != be32(twc_cd_scratch + 170)) return twc_cd_fail(TWC_CD_BAD_ROOT);
    }
    sectors = (bytes + 2047) >> 11;
    if (root > TWC_CD_MAX_LBA || sectors - 1 > TWC_CD_MAX_LBA - root)
        return twc_cd_fail(TWC_CD_BAD_LBA);
    /* Cache only validated mounted-disc metadata, never scratch contents. */
    cached_root = root; cached_bytes = bytes;
    /* Nonempty names have at least name[0] and their next byte (possibly NUL).
     * Collisions change only scan order; every lookup still checks ISO records. */
    key = ((twc_cd_u8)name[0] ^ (twc_cd_u8)name[1]) & 7;
    s = root_hints.sectors[key];
#if TWC_CONSOLE_MODE
    if (warming) s = 0;
#endif
    for (scan = 0; scan < sectors; ++scan) {
        twc_cd_u32 pos = 0, remaining = bytes - (s << 11);
        if (sector(root + s)) return -1;
        while (pos < 2048 && pos < remaining && twc_cd_scratch[pos]) {
            const twc_cd_u8 *p = twc_cd_scratch + pos;
            twc_cd_u32 j, length, matches;
#if TWC_CONSOLE_MODE
            int candidate;
#if TWC_CONSOLE_CD_COMPRESSION
            twc_cd_u32 encoded=0;
#endif
#endif
            if (p[0] < 34 || pos + p[0] > 2048 || pos + p[0] > remaining || p[32] > p[0] - 33)
                return twc_cd_fail(TWC_CD_BAD_DIRECTORY);
            length = p[32];
#if TWC_CONSOLE_CD_COMPRESSION
            if (length >= 2 && p[33+length-2] == ';' && p[33+length-1] == '2') {
                encoded = TWC_CD_FILE_PACKED;
                length -= 2;
            } else
#endif
            if (length >= 2 && p[33 + length - 2] == ';' && p[33 + length - 1] == '1') length -= 2;
            matches = 0;
            if (length == n) {
                for (j = 0; j < n && p[33 + j] == (twc_cd_u8)name[j]; ++j) {}
                matches = j == n;
            }
#if TWC_CONSOLE_MODE
            candidate = warming && length <= 12 ? fast_slot((const char *)p+33, length) : -1;
            if (matches || candidate >= 0) {
                twc_cd_u32 file_lba, file_bytes;
                if (p[1] || (p[25] & 0x82) || p[26] || p[27]) return twc_cd_fail(TWC_CD_UNSUPPORTED_FILE);
                file_lba = le32(p+2); file_bytes = le32(p+10);
                if (file_lba != be32(p+6) || file_bytes != be32(p+14))
                    return twc_cd_fail(TWC_CD_BAD_DIRECTORY);
                if (file_lba > TWC_CD_MAX_LBA || (file_bytes &&
                    ((file_bytes-1) >> 11) > TWC_CD_MAX_LBA-file_lba))
                    return twc_cd_fail(TWC_CD_BAD_LBA);
                if (candidate >= 0 && !fast_extents[candidate]) {
                    fast_extents[candidate] = fast_pack(file_lba, file_bytes);
#if TWC_CONSOLE_CD_COMPRESSION
                    if (encoded) fast_encoded[(unsigned)candidate >> 3] |= fast_bit[candidate & 7];
#endif
                }
#if TWC_CONSOLE_CD_COMPRESSION
                file_lba |= encoded;
#endif
                if (matches && !found) {
                    file->lba = file_lba; file->size = file_bytes;
                    root_hints.sectors[key] = (twc_cd_u8)s;
                    found = 1;
                    if (!warming) return 0;
                }
            }
#else
                if (matches) {
                    if (p[1] || (p[25] & 0x82) || p[26] || p[27]) return twc_cd_fail(TWC_CD_UNSUPPORTED_FILE);
                    file->lba = le32(p + 2); file->size = le32(p + 10);
                    if (file->lba != be32(p + 6) || file->size != be32(p + 14))
                        return twc_cd_fail(TWC_CD_BAD_DIRECTORY);
                    root_hints.sectors[key] = (twc_cd_u8)s;
                    return 0;
                }
#endif
            pos += p[0];
        }
        if (++s == sectors) s = 0;
    }
#if TWC_CONSOLE_MODE
    fast_ready = 1;
    if (found) return 0;
#endif
    return twc_cd_fail(TWC_CD_NOT_FOUND);
}
