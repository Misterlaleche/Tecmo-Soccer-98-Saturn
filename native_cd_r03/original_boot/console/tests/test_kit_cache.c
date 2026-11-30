/* Real cache C with only fixed Saturn MMIO and reservation addresses modeled.
 * The FNV consumer is independent: corrupt cached bytes must fail its compare. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../kit_cache.h"
#include "../../backend/twc_cd_internal.h"

/* Link the production reader for its actual shared name parser. Neither a
 * cache hit nor a miss is allowed to start optical I/O from this module. */
int twc_cd_hw_read_sectors(twc_cd_u32 lba, twc_cd_u32 sectors, twc_cd_u32 *dst)
{ (void)lba; (void)sectors; (void)dst; abort(); }
int twc_cd_hw_read_sectors_exact(twc_cd_u32 lba, twc_cd_u32 sectors,
                                twc_cd_u32 *dst, twc_cd_u32 bytes)
{ (void)lba; (void)sectors; (void)dst; (void)bytes; abort(); }

static struct { unsigned before; unsigned char bytes[0x30000]; unsigned after; } storage;
static struct { unsigned before; unsigned words[13917]; unsigned after; } source, target;
static unsigned char snapshot[0x30000];
static unsigned scene, status, entry, sp, low, saved_pr;

static unsigned reg(unsigned address)
{
    switch (address) {
    case 0x060792a5u: return scene;
    case 0x06078058u: return status;
    case 0x0607805cu: return sp;
    case 0x06078060u: return entry;
    case 0x06078064u: return low;
    case 0x060c77a8u: return saved_pr;
    default: fprintf(stderr, "Unexpected MMIO dereference %08x\n", address); abort();
    }
}

static unsigned long physical(const void *pointer)
{
    unsigned long p = (unsigned long)pointer;
    unsigned long base = (unsigned long)storage.bytes;
    if (p >= base && p < base + sizeof(storage.bytes)) return 0x002c0000u + p - base;
    base = (unsigned long)target.words;
    if (p >= base && p < base + sizeof(target.words) + 4u) return 0x0028c000u + p - base;
    base = (unsigned long)source.words;
    if (p >= base && p < base + sizeof(source.words) + 4u) return 0x0029a000u + p - base;
    return p;
}

#define TWC_KIT_CACHE_R8(a) reg(a)
#define TWC_KIT_CACHE_R16(a) reg(a)
#define TWC_KIT_CACHE_R32(a) reg(a)
#define TWC_KIT_CACHE_DATA ((void *)storage.bytes)
#define TWC_KIT_CACHE_METADATA ((void *)(storage.bytes + 0x2ffc0u))
#define TWC_KIT_CACHE_ADDRESS(p) physical(p)
#include "../kit_cache.c"

#define CHECK(c) do { if (!(c)) { \
    fprintf(stderr, "%s:%d: %s\n", __func__, __LINE__, #c); return 1; \
} } while (0)

static unsigned fnv(const void *data, unsigned bytes)
{
    const unsigned char *p = data;
    unsigned hash = 2166136261u;
    while (bytes--) hash = (hash ^ *p++) * 16777619u;
    return hash;
}

static void valid_gate(void)
{
    scene = 5;
    status = 0x80;
    entry = 0x060085e6;
    sp = 0x060c77a8;
    low = 0x060c7400;
    saved_pr = 0x06051bb8;
}

static void reset(void)
{
    memset(&storage, 0xa5, sizeof(storage));
    memset(&source, 0x5a, sizeof(source));
    memset(&target, 0x6c, sizeof(target));
    valid_gate();
    twc_kit_cache_reset();
}

static unsigned pattern(unsigned seed)
{
    unsigned i;
    for (i = 0; i < 13917u; ++i) source.words[i] = (seed << 24) ^ i ^ (i << 13);
    return fnv(source.words, 55668u);
}

static void put(const char *name, unsigned seed)
{
    unsigned hash = pattern(seed);
    twc_kit_cache_put(name, source.words, 55668u, hash);
}

static int hit(const char *name, unsigned seed)
{
    unsigned expected = 0xdeadbeefu, want = pattern(seed);
    memset(target.words, 0x6c, sizeof(target.words));
    /* Kernel capacity reaches the next live allocation. It is not file size. */
    CHECK(twc_kit_cache_get(name, target.words, 0x002f6648u - 0x0028c000u, &expected) == 55668u);
    CHECK(expected == want && fnv(target.words, 55668u) == expected);
    CHECK(memcmp(target.words, source.words, 55668u) == 0);
    CHECK(target.before == 0x6c6c6c6cu && target.after == 0x6c6c6c6cu);
    CHECK(source.before == 0x5a5a5a5au && source.after == 0x5a5a5a5au);
    CHECK(storage.before == 0xa5a5a5a5u && storage.after == 0xa5a5a5a5u);
    return 0;
}

static int miss(const char *name)
{
    unsigned expected = 0xdeadbeefu;
    memset(target.words, 0x6c, sizeof(target.words));
    CHECK(twc_kit_cache_get(name, target.words, sizeof(target.words), &expected) == 0);
    CHECK(expected == 0xdeadbeefu && target.words[0] == 0x6c6c6c6cu);
    CHECK(target.words[13916] == 0x6c6c6c6cu);
    return 0;
}

static int cold_hit_and_canaries(void)
{
    unsigned i;
    reset();
    CHECK(miss("TEXTM0.DAT") == 0);
    put("TEXTM0.DAT", 1);
    CHECK(hit("TEXTM0.DAT", 1) == 0);
    put("TEXTM1.DAT", 2);
    put("TEXHM1.DAT", 3);
    CHECK(hit("TEXTM1.DAT", 2) == 0 && hit("TEXHM1.DAT", 3) == 0);
    for (i = 167004u; i < 0x2ffc0u; ++i) CHECK(storage.bytes[i] == 0xa5);
    for (i = 0x2ffe0u; i < 0x30000u; ++i) CHECK(storage.bytes[i] == 0xa5);
    return 0;
}

static int all_names_and_variants(void)
{
    unsigned family, number;
    char name[16];
    reset();
    for (family = 0; family < 2u; ++family)
        for (number = 0; number < 19u; ++number) {
            sprintf(name, family ? "TEXHM%u.DAT" : "TEXTM%u.DAT", number);
            put(name, family * 19u + number);
            CHECK(hit(name, family * 19u + number) == 0);
        }
    put("TEXTM7.DAT", 39);
    put("TEXHM7.DAT", 40);
    CHECK(hit("TEXTM7.DAT", 39) == 0 && hit("TEXHM7.DAT", 40) == 0);
    return 0;
}

static int rejects_name_aliases(void)
{
    static const char *bad[] = {"", "T", "TEXTM", "TEXTM.DAT", "TEXTM00.DAT",
        "TEXTM01.DAT", "TEXTM19.DAT", "TEXHM19.DAT", "TEXTM018.DAT", "TEXTM-1.DAT",
        "TEXTM1.BIN", "TEXTM1.DAT;1", "TEXTM1.DATX", "textm1.dat", "TEXTM1.dat",
        "TEXGM.DAT", "TEXHM1.DAT/", "TEXTN1.DAT"};
    unsigned i, expected = 0;
    reset();
    put("TEXTM1.DAT", 1);
    for (i = 0; i < sizeof(bad) / sizeof(bad[0]); ++i) {
        put("TEXTM1.DAT", 1);
        twc_kit_cache_put(bad[i], source.words, 55668, 1);
        CHECK(miss(bad[i]) == 0);
        CHECK(!twc_kit_cache_active);
    }
    CHECK(twc_kit_cache_get(NULL, target.words, 55668, &expected) == 0);
    twc_kit_cache_put(NULL, source.words, 55668, 1);
    put("TEXTM1.DAT", 1);
    CHECK(hit("TEXTM1.DAT", 1) == 0);
    return 0;
}

static int fifo_replacement_and_existing_key_updates(void)
{
    reset();
    put("TEXTM0.DAT", 1); put("TEXTM1.DAT", 2); put("TEXHM1.DAT", 3);
    CHECK(hit("TEXTM0.DAT", 1) == 0);
    CHECK(hit("TEXTM0.DAT", 1) == 0);
    CHECK(hit("TEXTM0.DAT", 1) == 0);
    put("TEXTM18.DAT", 4);
    CHECK(miss("TEXTM0.DAT") == 0);
    CHECK(hit("TEXTM1.DAT", 2) == 0 && hit("TEXHM1.DAT", 3) == 0 && hit("TEXTM18.DAT", 4) == 0);
    put("TEXTM1.DAT", 5);
    CHECK(hit("TEXTM1.DAT", 5) == 0);
    put("TEXTM2.DAT", 6); /* Updating an existing key does not advance FIFO. */
    CHECK(miss("TEXTM1.DAT") == 0 && hit("TEXTM2.DAT", 6) == 0);
    return 0;
}

static int strict_frame_gate_and_invalidation(void)
{
    unsigned variant, expected = 0;
    for (variant = 0; variant < 8u; ++variant) {
        reset(); put("TEXTM0.DAT", 1);
        CHECK(hit("TEXTM0.DAT", 1) == 0);
        memcpy(snapshot, storage.bytes, sizeof(snapshot));
        switch (variant) {
        case 0: scene = 1; break;
        case 1: status = 0; break;
        case 2: status = 0x90; break; /* Currently running: saved frame is stale. */
        case 3: entry = 0x060086f4; break; /* View selection. */
        case 4: sp = 0xdeadbeef; break; /* Never dereference the untrusted SP. */
        case 5: low = 0x060c7800; break;
        case 6: saved_pr = 0x06051c14; break; /* Already confirmed, same task. */
        default: saved_pr = 0x060089c4; break; /* Versus wait, same entry85e6. */
        }
        CHECK(twc_kit_cache_get("TEXTM0.DAT", target.words, 55668, &expected) == 0);
        CHECK(!twc_kit_cache_active && memcmp(snapshot, storage.bytes, sizeof(snapshot)) == 0);
        twc_kit_cache_put("TEXTM0.DAT", source.words, 55668, 1);
        CHECK(memcmp(snapshot, storage.bytes, sizeof(snapshot)) == 0);
        valid_gate();
        CHECK(miss("TEXTM0.DAT") == 0); /* Cannot reuse metadata from retired ownership. */
    }
    reset(); saved_pr = 0x06051d30;
    put("TEXHM18.DAT", 7);
    CHECK(hit("TEXHM18.DAT", 7) == 0);
    return 0;
}

static int reset_and_outside_gate_never_write_low_ram(void)
{
    unsigned expected = 0;
    reset();
    memcpy(snapshot, storage.bytes, sizeof(snapshot));
    scene = 0;
    twc_kit_cache_put("TEXTM0.DAT", source.words, 55668, 1);
    CHECK(twc_kit_cache_get("TEXTM0.DAT", target.words, 55668, &expected) == 0);
    CHECK(!twc_kit_cache_active && memcmp(snapshot, storage.bytes, sizeof(snapshot)) == 0);
    valid_gate(); put("TEXTM0.DAT", 1);
    CHECK(hit("TEXTM0.DAT", 1) == 0);
    memcpy(snapshot, storage.bytes, sizeof(snapshot));
    twc_kit_cache_reset();
    CHECK(!twc_kit_cache_active && memcmp(snapshot, storage.bytes, sizeof(snapshot)) == 0);
    CHECK(miss("TEXTM0.DAT") == 0);
    return 0;
}

static int scene_load_boundary_discards_old_cache(void)
{
    unsigned expected = 0;
    reset(); put("TEXTM0.DAT", 1);
    CHECK(hit("TEXTM0.DAT", 1) == 0);
    CHECK(twc_kit_cache_get("UNRELATED.DAT", target.words, 55668, &expected) == 0);
    CHECK(!twc_kit_cache_active);
    CHECK(miss("TEXTM0.DAT") == 0);
    put("TEXTM0.DAT", 1);
    CHECK(hit("TEXTM0.DAT", 1) == 0);
    memcpy(snapshot, storage.bytes, sizeof(snapshot));
    CHECK(twc_kit_cache_get("MSG_OUT.DAT", target.words, 65536, &expected) == 0);
    CHECK(!twc_kit_cache_active && memcmp(snapshot, storage.bytes, sizeof(snapshot)) == 0);
    CHECK(miss("TEXTM0.DAT") == 0);
    return 0;
}

static int out_of_scope_reads_invalidate_before_write(void)
{
    static const struct { unsigned address, capacity; } cases[] = {
        {0x002bfffcu, 4}, {0x002bfffcu, 8}, {0x002c0000u, 4},
        {0x002effc0u, 4}, {0x002effffu, 1}, {0x002f0000u, 4},
        {0x202c0000u, 4}, {0x002bfffcu, 0xffffffffu}, {0x002c0000u, 0}
    };
    unsigned i, expected = 0;
    for (i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i) {
        reset(); put("TEXTM0.DAT", 1);
        CHECK(hit("TEXTM0.DAT", 1) == 0);
        memcpy(snapshot, storage.bytes, sizeof(snapshot));
        CHECK(twc_kit_cache_get("OTHER.DAT", (void *)(unsigned long)cases[i].address,
                               cases[i].capacity, &expected) == 0);
        CHECK(memcmp(snapshot, storage.bytes, sizeof(snapshot)) == 0);
        CHECK(!twc_kit_cache_active && miss("TEXTM0.DAT") == 0);
    }
    reset(); put("TEXTM0.DAT", 1);
    memcpy(snapshot, storage.bytes, sizeof(snapshot));
    twc_kit_cache_put("TEXHM1.DAT", storage.bytes, 55668, 1);
    CHECK(!twc_kit_cache_active && memcmp(snapshot, storage.bytes, sizeof(snapshot)) == 0);
    return 0;
}

static int invalid_capacity_and_alignment_are_misses(void)
{
    unsigned expected = 0x12345678u;
    reset();
    pattern(1);
    twc_kit_cache_put("TEXTM0.DAT", source.words, 55664, 1);
    twc_kit_cache_put("TEXTM0.DAT", source.words, 55672, 1);
    twc_kit_cache_put("TEXTM0.DAT", (unsigned char *)source.words + 1, 55668, 1);
    twc_kit_cache_put("TEXTM0.DAT", NULL, 55668, 1);
    twc_kit_cache_put("TEXTM0.DAT", (const void *)0x00200000u, 55668, 1);
    CHECK(miss("TEXTM0.DAT") == 0);
    put("TEXTM0.DAT", 1);
    memcpy(snapshot, storage.bytes, sizeof(snapshot));
    twc_kit_cache_put("TEXTM0.DAT", source.words, 55672, 1);
    CHECK(!twc_kit_cache_active && memcmp(snapshot, storage.bytes, sizeof(snapshot)) == 0);
    put("TEXTM0.DAT", 1);
    memset(target.words, 0x6c, sizeof(target.words));
    CHECK(twc_kit_cache_get("TEXTM0.DAT", target.words, 55667, &expected) == 0);
    CHECK(twc_kit_cache_get("TEXTM0.DAT", target.words, 0, &expected) == 0);
    CHECK(twc_kit_cache_get("TEXTM0.DAT", NULL, 55668, &expected) == 0);
    CHECK(twc_kit_cache_get("TEXTM0.DAT", target.words, 55668, NULL) == 0);
    CHECK(twc_kit_cache_get("TEXTM0.DAT", (unsigned char *)target.words + 1, 55668, &expected) == 0);
    CHECK(twc_kit_cache_get("TEXTM0.DAT", (void *)0x002a8000u, 55668, &expected) == 0);
    CHECK(target.words[0] == 0x6c6c6c6cu && target.words[13916] == 0x6c6c6c6cu);
    CHECK(expected == 0x12345678u && target.after == 0x6c6c6c6cu);
    put("TEXTM0.DAT", 1);
    CHECK(hit("TEXTM0.DAT", 1) == 0);
    return 0;
}

static int stored_hash_rejects_corrupted_payload(void)
{
    unsigned expected = 0, original;
    reset(); original = pattern(23);
    twc_kit_cache_put("TEXTM0.DAT", source.words, 55668, original);
    CHECK(hit("TEXTM0.DAT", 23) == 0);
    storage.bytes[101] ^= 0x80;
    CHECK(twc_kit_cache_get("TEXTM0.DAT", target.words, 55668, &expected) == 55668);
    CHECK(expected == original && fnv(target.words, 55668) != expected);
    /* No expected hash is recomputed from the corrupt cached bytes. The
     * production reader must turn this same mismatch into its real error. */
    return 0;
}

static int hit_miss_diagnostics(void)
{
    const unsigned *counters = (const unsigned *)(storage.bytes + 0x2ffd8u);
    reset();
    CHECK(miss("TEXTM0.DAT") == 0);
    CHECK(counters[0] == 0 && counters[1] == 1);
    put("TEXTM0.DAT", 1);
    CHECK(hit("TEXTM0.DAT", 1) == 0 && hit("TEXTM0.DAT", 1) == 0);
    CHECK(counters[0] == 2 && counters[1] == 1);
    CHECK(miss("TEXTM1.DAT") == 0);
    CHECK(counters[0] == 2 && counters[1] == 2);
    return 0;
}

static int actual_native_p2_capacity(void)
{
    unsigned expected = 0, original;
    reset(); original = pattern(77);
    twc_kit_cache_put("TEXHM17.DAT", source.words, 55668, original);
    memset(source.words, 0x5a, sizeof(source.words));
    CHECK(twc_kit_cache_get("TEXHM17.DAT", source.words,
                           0x002f6648u - 0x0029a000u, &expected) == 55668u);
    CHECK(expected == original && fnv(source.words, 55668) == original);
    CHECK(source.before == 0x5a5a5a5au && source.after == 0x5a5a5a5au);
    return 0;
}

int main(int argc, char **argv)
{
    static const struct { const char *name; int (*run)(void); } cases[] = {
        {"cold_hit_and_canaries", cold_hit_and_canaries},
        {"all_names_and_variants", all_names_and_variants},
        {"rejects_name_aliases", rejects_name_aliases},
        {"fifo_replacement_and_existing_key_updates", fifo_replacement_and_existing_key_updates},
        {"strict_frame_gate_and_invalidation", strict_frame_gate_and_invalidation},
        {"reset_and_outside_gate_never_write_low_ram", reset_and_outside_gate_never_write_low_ram},
        {"scene_load_boundary_discards_old_cache", scene_load_boundary_discards_old_cache},
        {"out_of_scope_reads_invalidate_before_write", out_of_scope_reads_invalidate_before_write},
        {"invalid_capacity_and_alignment_are_misses", invalid_capacity_and_alignment_are_misses},
        {"stored_hash_rejects_corrupted_payload", stored_hash_rejects_corrupted_payload},
        {"hit_miss_diagnostics", hit_miss_diagnostics},
        {"actual_native_p2_capacity", actual_native_p2_capacity}
    };
    unsigned i;
    if (argc != 2) return 2;
    for (i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i)
        if (!strcmp(argv[1], cases[i].name)) return cases[i].run();
    return 2;
}
