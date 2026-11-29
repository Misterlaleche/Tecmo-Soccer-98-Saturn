#include "twc_import.h"
#include "import_blob_constants.h"

#define TWC_GUARD_BEFORE 0x13579bdfu
#define TWC_GUARD_AFTER  0x2468ace0u

typedef struct TwcPaletteCode {
    TwcU32 before;
    unsigned char code[TWC_PAL_CODE_BYTES];
    TwcU32 after;
} TwcPaletteCode;
typedef struct TwcTextureCode {
    TwcU32 before;
    unsigned char code[TWC_TEX_CODE_BYTES];
    TwcU32 after;
} TwcTextureCode;

static unsigned char pristine_palette[TWC_PAL_CODE_BYTES] __attribute__((aligned(4)));
static unsigned char pristine_texture[TWC_TEX_CODE_BYTES] __attribute__((aligned(4)));
static TwcPaletteCode palette_code __attribute__((aligned(4)));
static TwcTextureCode texture_code __attribute__((aligned(4)));

volatile TwcImportEvidence twc_import_evidence __attribute__((used, externally_visible));
volatile TwcResourceEvidence twc_resource_records[2] __attribute__((used, externally_visible));

extern TwcU32 twc_call_original_importer(volatile TwcNativeCall *call);
extern void twc_import_arithmetic_shift(void);

typedef struct TwcExpectedCopy {
    const void *source;
    void *destination;
    TwcU32 bytes;
} TwcExpectedCopy;
static TwcExpectedCopy expected_copies[4];
static TwcU32 expected_copy_count;
static TwcU32 next_copy;
static volatile TwcResourceEvidence *active_record;

TwcU32 twc_fnv1a32(const volatile unsigned char *data, TwcU32 bytes)
{
    TwcU32 value = 2166136261u;
    while (bytes-- != 0u) {
        value ^= *data++;
        value *= 16777619u;
    }
    return value;
}

static TwcU32 read_be32(const unsigned char *p)
{
    return ((TwcU32)p[0] << 24) | ((TwcU32)p[1] << 16) |
           ((TwcU32)p[2] << 8) | (TwcU32)p[3];
}

static TwcU32 read_be16(const unsigned char *p)
{
    return ((TwcU32)p[0] << 8) | (TwcU32)p[1];
}

static void write_be32(unsigned char *p, TwcU32 value)
{
    p[0] = (unsigned char)(value >> 24);
    p[1] = (unsigned char)(value >> 16);
    p[2] = (unsigned char)(value >> 8);
    p[3] = (unsigned char)value;
}

static int fail(TwcU32 error, TwcU32 index, TwcU32 expected, TwcU32 actual)
{
    if (twc_import_evidence.error == 0u) {
        twc_import_evidence.error = error;
        twc_import_evidence.failed_index = index;
        twc_import_evidence.expected = expected;
        twc_import_evidence.actual = actual;
    }
    if (active_record != JO_NULL)
        active_record->error = twc_import_evidence.error;
    return 0;
}

/* Original 0x0605d2a8 takes source, destination, bytes in R4, R5, R6.
 * The importer itself chooses each pointer and length. A copy is accepted only
 * when that choice exactly matches the already validated reservation. */
void __attribute__((noinline, used, externally_visible))
twc_import_copy_bridge(const void *source, void *destination, TwcU32 bytes)
{
    TwcExpectedCopy *expected;
    ++twc_import_evidence.bridge_calls_attempted;
    if (next_copy >= expected_copy_count) {
        fail(TWC_IMPORT_COPY_CONTRACT, next_copy, expected_copy_count, next_copy + 1u);
        return;
    }
    expected = &expected_copies[next_copy];
    if (source != expected->source || destination != expected->destination || bytes != expected->bytes) {
        fail(TWC_IMPORT_COPY_CONTRACT, next_copy, expected->bytes, bytes);
        return;
    }
    ++next_copy;
    jo_dma_copy(source, destination, bytes);
    ++twc_import_evidence.bridge_copies_completed;
    twc_import_evidence.bridge_bytes_copied += bytes;
    ++active_record->bridge_copies_completed;
    active_record->bridge_bytes_copied += bytes;
}

static int load_code(const char *filename, unsigned char *destination,
                     TwcU32 required_bytes, TwcU32 required_fnv, TwcU32 *observed_fnv)
{
    int length = 0;
    char *data = jo_fs_read_file(filename, &length);
    if (data == JO_NULL)
        return fail(TWC_IMPORT_CODE_READ, 0u, required_bytes, 0u);
    if (length < 0 || (TwcU32)length != required_bytes) {
        jo_free(data);
        return fail(TWC_IMPORT_CODE_LENGTH, 0u, required_bytes, (TwcU32)length);
    }
    *observed_fnv = twc_fnv1a32((const unsigned char *)data, required_bytes);
    if (*observed_fnv != required_fnv) {
        jo_free(data);
        return fail(TWC_IMPORT_CODE_HASH, 0u, required_fnv, *observed_fnv);
    }
    jo_memcpy(destination, data, required_bytes);
    jo_free(data);
    return 1;
}

int twc_import_init(void)
{
    TwcU32 observed = 0;
    twc_import_evidence.magic = 0x54574933u; /* TWI3 */
    twc_import_evidence.version = 3u;
    twc_import_evidence.bytes = sizeof(twc_import_evidence);
    if (!load_code("PALIMP.BIN", pristine_palette, TWC_PAL_CODE_BYTES,
                   TWC_PAL_CODE_FNV, &observed))
        return 0;
    twc_import_evidence.palette_code_fnv1a32 = observed;
    if (!load_code("TEXIMP.BIN", pristine_texture, TWC_TEX_CODE_BYTES,
                   TWC_TEX_CODE_FNV, &observed))
        return 0;
    twc_import_evidence.texture_code_fnv1a32 = observed;
    twc_import_evidence.code_ready = 1u;
    return 1;
}

static int context_ok(volatile TwcNativeCall *call)
{
    if (call->gbr_before != call->gbr_after)
        return fail(TWC_IMPORT_CONTEXT, 0u, call->gbr_before, call->gbr_after);
    if (call->sp_before != call->sp_after)
        return fail(TWC_IMPORT_CONTEXT, 1u, call->sp_before, call->sp_after);
    /* Arithmetic flags are caller-clobbered; the interrupt mask must survive. */
    if ((call->sr_before & 0xf0u) != (call->sr_after & 0xf0u))
        return fail(TWC_IMPORT_CONTEXT, 2u, call->sr_before, call->sr_after);
    return 1;
}

static int guards_ok(void)
{
    TwcU32 valid = palette_code.before == TWC_GUARD_BEFORE &&
                   palette_code.after == TWC_GUARD_AFTER &&
                   texture_code.before == TWC_GUARD_BEFORE &&
                   texture_code.after == TWC_GUARD_AFTER;
    twc_import_evidence.guards_intact = valid;
    return valid ? 1 : fail(TWC_IMPORT_GUARD, 0u, 1u, valid);
}

int twc_import_resource(const unsigned char *data, TwcU32 bytes,
                        const TwcResourceSpec *spec, const jo_palette *palette,
                        volatile TwcResourceEvidence *record)
{
    TwcU32 i, offset, count, palette_address, vram_base, returned;
    TwcU32 attempts = record->load_attempts + 1u;
    TwcU32 completed = record->completed_loads;
    volatile TwcU32 *words = (volatile TwcU32 *)record;
    jo_img_8bits image;
    volatile TwcNativeCall *call;
    int sprite;

    for (i = 0u; i < sizeof(*record) / sizeof(TwcU32); ++i)
        words[i] = 0u;
    active_record = record;
    record->id = spec->id;
    record->load_attempts = attempts;
    record->completed_loads = completed;
    record->logical_bytes = bytes;
    record->expected_fnv1a32 = spec->fnv1a32;
    record->source_fs_start = spec->source_fs_start;
    twc_import_evidence.error = 0u;
    twc_import_evidence.failed_index = 0u;
    twc_import_evidence.expected = 0u;
    twc_import_evidence.actual = 0u;
    twc_import_evidence.source_resource_id = spec->id;
    if (twc_import_evidence.code_ready != 1u)
        return fail(TWC_IMPORT_CODE_READ, 0u, 1u, 0u);
    if (bytes != spec->bytes)
        return fail(TWC_IMPORT_RESOURCE_LENGTH, 0u, spec->bytes, bytes);
    record->actual_fnv1a32 = twc_fnv1a32(data, bytes);
    if (record->actual_fnv1a32 != spec->fnv1a32)
        return fail(TWC_IMPORT_RESOURCE_HASH, 0u, spec->fnv1a32, record->actual_fnv1a32);
    record->verify_mask |= TWC_VERIFY_FILE;
    if (read_be32(data + 8u) != 16u || read_be32(data + 524u) != spec->texture_count)
        return fail(TWC_IMPORT_LAYOUT, 0u, spec->texture_count, read_be32(data + 524u));
    count = spec->texture_count;
    if (count == 0u || count > 4u)
        return fail(TWC_IMPORT_LAYOUT, 1u, 4u, count);
    record->texture_count = count;
    offset = 528u + count * 4u;
    for (i = 0u; i < count; ++i) {
        const unsigned char *descriptor = data + 528u + i * 4u;
        volatile TwcTextureEvidence *texture = &record->textures[i];
        texture->width = read_be16(descriptor);
        texture->height = descriptor[2];
        texture->format = descriptor[3];
        if (texture->width != spec->width || texture->height != spec->height || texture->format != 2u)
            return fail(TWC_IMPORT_LAYOUT, i, 2u, texture->format);
        texture->pixel_bytes = texture->width * texture->height;
        texture->payload_offset = offset;
        offset += texture->pixel_bytes;
        if (offset > bytes)
            return fail(TWC_IMPORT_LAYOUT, i, bytes, offset);
        record->pixel_bytes += texture->pixel_bytes;
    }
    if (offset != bytes)
        return fail(TWC_IMPORT_LAYOUT, count, bytes, offset);
    record->verify_mask |= TWC_VERIFY_LAYOUT;
    if (palette->data == JO_NULL || palette->id < 0 || palette->id >= 8)
        return fail(TWC_IMPORT_PALETTE, 0u, 1u, 0u);
    palette_address = (TwcU32)palette->data - 2u;
    if (palette_address != JO_VDP2_CRAM + (TwcU32)palette->id * 512u)
        return fail(TWC_IMPORT_PALETTE, 1u, JO_VDP2_CRAM + (TwcU32)palette->id * 512u, palette_address);
    record->palette_address = palette_address;
    record->palette_colors = 256u;

    /* The caller has shown black frames before reclaiming the preceding scene. */
    jo_sprite_free_all();
    image.data = JO_NULL;
    for (i = 0u; i < count; ++i) {
        volatile TwcTextureEvidence *texture = &record->textures[i];
        void *reserved_pixels;
        image.width = (unsigned short)texture->width;
        image.height = (unsigned short)texture->height;
        sprite = jo_sprite_add_8bits_image(&image);
        if (sprite < 0 || (TwcU32)sprite != i)
            return fail(TWC_IMPORT_SPRITES, i, i, (TwcU32)sprite);
        texture->sprite_id = (TwcU32)sprite;
        reserved_pixels = jo_sprite_get_raw_data(sprite);
        texture->vram_address = (TwcU32)reserved_pixels;
        texture->definition_address = (TwcU32)&__jo_sprite_def[sprite];
        if (i != 0u && texture->vram_address != record->textures[i - 1u].vram_address + record->textures[i - 1u].pixel_bytes)
            return fail(TWC_IMPORT_VRAM_LAYOUT, i,
                        record->textures[i - 1u].vram_address + record->textures[i - 1u].pixel_bytes,
                        texture->vram_address);
    }
    vram_base = record->textures[0].vram_address;
    if (vram_base < JO_VDP1_VRAM + JO_VDP1_TEXTURE_DEF_BASE_ADDRESS ||
        vram_base + record->pixel_bytes > JO_VDP1_USER_AREA_END_ADDR)
        return fail(TWC_IMPORT_VRAM_LAYOUT, 4u, JO_VDP1_USER_AREA_END_ADDR, vram_base + record->pixel_bytes);

    /* Recreate the executable copies from unchanged CD bytes for every load. */
    if (twc_fnv1a32(pristine_palette, TWC_PAL_CODE_BYTES) != TWC_PAL_CODE_FNV ||
        twc_fnv1a32(pristine_texture, TWC_TEX_CODE_BYTES) != TWC_TEX_CODE_FNV)
        return fail(TWC_IMPORT_CODE_HASH, 1u, 1u, 0u);
    palette_code.before = texture_code.before = TWC_GUARD_BEFORE;
    palette_code.after = texture_code.after = TWC_GUARD_AFTER;
    jo_memcpy(palette_code.code, pristine_palette, TWC_PAL_CODE_BYTES);
    jo_memcpy(texture_code.code, pristine_texture, TWC_TEX_CODE_BYTES);
    write_be32(palette_code.code + 0xa0u, (TwcU32)&twc_import_copy_bridge);
    write_be32(texture_code.code + 0x158u, (TwcU32)&__jo_sprite_def[0]);
    write_be32(texture_code.code + 0x160u, vram_base - JO_VDP1_VRAM);
    write_be32(texture_code.code + 0x164u, (TwcU32)&twc_import_arithmetic_shift);
    write_be32(texture_code.code + 0x168u, vram_base);
    write_be32(texture_code.code + 0x16cu, (TwcU32)&twc_import_copy_bridge);
    jo_cpu_cache_purge();

    expected_copies[0].source = data + 12u;
    expected_copies[0].destination = (void *)palette_address;
    expected_copies[0].bytes = 512u;
    expected_copy_count = 1u;
    next_copy = 0u;
    call = &twc_import_evidence.palette_call;
    call->entry = (TwcU32)palette_code.code;
    call->source = (TwcU32)(data + 12u);
    call->argument5 = (TwcU32)palette->id * 16u;
    call->argument6 = 16u;
    twc_call_original_importer(call);
    ++twc_import_evidence.palette_calls_completed;
    ++record->native_calls_completed;
    if (!context_ok(call) || !guards_ok())
        return 0;
    if (twc_import_evidence.error != 0u || next_copy != 1u)
        return fail(TWC_IMPORT_COPY_CONTRACT, 5u, 1u, next_copy);
    record->palette_source_fnv1a32 = twc_fnv1a32(data + 12u, 512u);
    record->palette_ram_fnv1a32 = twc_fnv1a32((const volatile unsigned char *)palette_address, 512u);
    if (record->palette_source_fnv1a32 != record->palette_ram_fnv1a32)
        return fail(TWC_IMPORT_PALETTE_HASH, 0u, record->palette_source_fnv1a32, record->palette_ram_fnv1a32);
    record->verify_mask |= TWC_VERIFY_PALETTE;

    for (i = 0u; i < count; ++i) {
        expected_copies[i].source = data + record->textures[i].payload_offset;
        expected_copies[i].destination = (void *)record->textures[i].vram_address;
        expected_copies[i].bytes = record->textures[i].pixel_bytes;
        /* The original routine must rebuild these, not merely agree with rows
         * that the allocator happened to initialize to the same values. */
        __jo_sprite_def[i].width = 0u;
        __jo_sprite_def[i].height = 0u;
        __jo_sprite_def[i].adr = 0u;
        __jo_sprite_def[i].size = 0u;
    }
    expected_copy_count = count;
    next_copy = 0u;
    call = &twc_import_evidence.texture_call;
    call->entry = (TwcU32)texture_code.code;
    call->source = (TwcU32)(data + 524u);
    call->argument5 = 0u; /* Bounded first-index path; table is our first reservation. */
    call->argument6 = 0u;
    returned = twc_call_original_importer(call);
    ++twc_import_evidence.texture_calls_completed;
    ++record->native_calls_completed;
    if (!context_ok(call) || !guards_ok())
        return 0;
    if (twc_import_evidence.error != 0u || next_copy != count)
        return fail(TWC_IMPORT_COPY_CONTRACT, 6u, count, next_copy);
    if (returned != count)
        return fail(TWC_IMPORT_RETURN, 0u, count, returned);

    for (i = 0u; i < count; ++i) {
        volatile TwcTextureEvidence *texture = &record->textures[i];
        const jo_texture_definition *definition = &__jo_sprite_def[i];
        TwcU32 wanted_size = ((texture->width & 0x1f8u) << 5) | texture->height;
        if (definition->width != texture->width || definition->height != texture->height ||
            definition->adr != ((texture->vram_address - JO_VDP1_VRAM) >> 3) || definition->size != wanted_size)
            return fail(TWC_IMPORT_DEFINITION, i, wanted_size, definition->size);
        texture->source_fnv1a32 = twc_fnv1a32(data + texture->payload_offset, texture->pixel_bytes);
        texture->vram_fnv1a32 = twc_fnv1a32((const volatile unsigned char *)texture->vram_address, texture->pixel_bytes);
        if (texture->source_fnv1a32 != texture->vram_fnv1a32)
            return fail(TWC_IMPORT_PIXELS_HASH, i, texture->source_fnv1a32, texture->vram_fnv1a32);
    }
    record->verify_mask |= TWC_VERIFY_TEXTURES | TWC_VERIFY_NATIVE;
    ++record->completed_loads;
    active_record = JO_NULL;
    return 1;
}
