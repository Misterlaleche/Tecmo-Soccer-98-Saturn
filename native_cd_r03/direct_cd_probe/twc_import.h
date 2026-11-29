#ifndef TWC_IMPORT_H
#define TWC_IMPORT_H

#include <jo/jo.h>

/* Evidence structures deliberately use only 32-bit words. SH-2 RAM is big endian. */
typedef unsigned TwcU32;
typedef char TwcU32MustBeFourBytes[(sizeof(TwcU32) == 4) ? 1 : -1];

enum {
    TWC_IMPORT_OK = 0,
    TWC_IMPORT_CODE_READ = 1,
    TWC_IMPORT_CODE_LENGTH = 2,
    TWC_IMPORT_CODE_HASH = 3,
    TWC_IMPORT_RESOURCE_LENGTH = 4,
    TWC_IMPORT_RESOURCE_HASH = 5,
    TWC_IMPORT_LAYOUT = 6,
    TWC_IMPORT_PALETTE = 7,
    TWC_IMPORT_SPRITES = 8,
    TWC_IMPORT_VRAM_LAYOUT = 9,
    TWC_IMPORT_COPY_CONTRACT = 10,
    TWC_IMPORT_PALETTE_HASH = 11,
    TWC_IMPORT_PIXELS_HASH = 12,
    TWC_IMPORT_DEFINITION = 13,
    TWC_IMPORT_RETURN = 14,
    TWC_IMPORT_CONTEXT = 15,
    TWC_IMPORT_GUARD = 16
};

enum {
    TWC_VERIFY_FILE = 1u,
    TWC_VERIFY_LAYOUT = 2u,
    TWC_VERIFY_PALETTE = 4u,
    TWC_VERIFY_TEXTURES = 8u,
    TWC_VERIFY_NATIVE = 16u,
    TWC_VERIFY_ALL = 31u
};

typedef struct TwcResourceSpec {
    TwcU32 id;
    const char *filename;
    TwcU32 bytes;
    TwcU32 fnv1a32;
    TwcU32 texture_count;
    TwcU32 width;
    TwcU32 height;
    TwcU32 source_fs_start;
} TwcResourceSpec;

typedef struct TwcTextureEvidence {
    TwcU32 width;
    TwcU32 height;
    TwcU32 format;
    TwcU32 payload_offset;
    TwcU32 pixel_bytes;
    TwcU32 sprite_id;
    TwcU32 vram_address;
    TwcU32 source_fnv1a32;
    TwcU32 vram_fnv1a32;
    TwcU32 definition_address;
} TwcTextureEvidence;

typedef struct TwcResourceEvidence {
    TwcU32 id;
    TwcU32 load_attempts;
    TwcU32 completed_loads;
    TwcU32 logical_bytes;
    TwcU32 expected_fnv1a32;
    TwcU32 actual_fnv1a32;
    TwcU32 source_fs_start;
    TwcU32 palette_address;
    TwcU32 palette_colors;
    TwcU32 palette_source_fnv1a32;
    TwcU32 palette_ram_fnv1a32;
    TwcU32 texture_count;
    TwcU32 pixel_bytes;
    TwcU32 native_calls_completed;
    TwcU32 bridge_copies_completed;
    TwcU32 bridge_bytes_copied;
    TwcU32 verify_mask;
    TwcU32 error;
    TwcTextureEvidence textures[4];
} TwcResourceEvidence;

/* The assembler wrapper reads these fixed offsets; do not rearrange. */
typedef struct TwcNativeCall {
    TwcU32 entry;
    TwcU32 source;
    TwcU32 argument5;
    TwcU32 argument6;
    TwcU32 gbr_before;
    TwcU32 gbr_after;
    TwcU32 sp_before;
    TwcU32 sp_after;
    TwcU32 sr_before;
    TwcU32 sr_after;
    TwcU32 result;
} TwcNativeCall;

typedef struct TwcImportEvidence {
    TwcU32 magic;
    TwcU32 version;
    TwcU32 bytes;
    TwcU32 code_ready;
    TwcU32 palette_code_fnv1a32;
    TwcU32 texture_code_fnv1a32;
    TwcU32 error;
    TwcU32 failed_index;
    TwcU32 expected;
    TwcU32 actual;
    TwcU32 palette_calls_completed;
    TwcU32 texture_calls_completed;
    TwcU32 bridge_calls_attempted;
    TwcU32 bridge_copies_completed;
    TwcU32 bridge_bytes_copied;
    TwcU32 source_resource_id;
    TwcU32 guards_intact;
    TwcNativeCall palette_call;
    TwcNativeCall texture_call;
} TwcImportEvidence;

extern volatile TwcImportEvidence twc_import_evidence;
extern volatile TwcResourceEvidence twc_resource_records[2];

int twc_import_init(void);
int twc_import_resource(const unsigned char *data, TwcU32 bytes,
                        const TwcResourceSpec *spec, const jo_palette *palette,
                        volatile TwcResourceEvidence *record);
TwcU32 twc_fnv1a32(const volatile unsigned char *data, TwcU32 bytes);

#endif
