#include "twc_runtime.h"
#include "import_blob_constants.h"
#include "twc_cd_smoke.h"

/* These are verified decoded assets from the World Cup catalog. The separate
 * World Soccer title export is intentionally not selected by this runtime. */
static const TwcResourceSpec resources[2] = {
    {1u, "TECMO.DAT", 56980u, 0x5797cf22u, 1u, 504u, 112u, 9573264u},
    {2u, "TITLE_W.BIN", 315936u, 0x70595bddu, 4u, 352u, 224u, 9946180u}
};

volatile TwcRuntimeEvidence twc_runtime __attribute__((used, externally_visible)) = {
    .magic = 0x54575233u, /* TWR3 */
    .version = 3u,
    .bytes = sizeof(TwcRuntimeEvidence),
    .screen_width = 352u,
    .screen_height = 224u
};
static jo_palette resource_palette;

static void update_cd_stats(void)
{
    unsigned frames, bytes, files;
    jo_fs_get_read_stats(&frames, &bytes, &files, false);
    twc_runtime.cd_physical_bytes = bytes;
    twc_runtime.cd_files = files;
    twc_runtime.cd_vblanks = frames;
    twc_runtime.heap_percent = jo_memory_usage_percent();
}

static void draw_hud(void)
{
    jo_clear_screen();
    jo_printf(0, 0, "R03 NATIVE CD READER  B:INFO");
    if (twc_cd_smoke.phase == TWC_CD_SMOKE_FINISHED) {
        if (twc_cd_smoke.passed != 0u)
            jo_printf(0, 1, "STANDALONE CD: PASS  %u BYTES", twc_cd_smoke.file_bytes);
        else
            jo_printf(0, 1, "STANDALONE CD: FAIL %u/%08X", twc_cd_smoke.error, twc_cd_smoke.backend.code);
    }
    if (twc_runtime.phase == TWC_PHASE_ERROR) {
        jo_printf(1, 5, "RESOURCE IMPORT STOPPED");
        jo_printf(1, 7, "Runtime code: %u", twc_runtime.error);
        jo_printf(1, 8, "Native import code: %u", twc_import_evidence.error);
        jo_printf(1, 10, "Index: %u", twc_import_evidence.failed_index);
        jo_printf(1, 11, "Expected: %08X", twc_import_evidence.expected);
        jo_printf(1, 12, "Actual:   %08X", twc_import_evidence.actual);
        jo_printf(1, 16, "START: Saturn CD player");
        return;
    }
    if (twc_runtime.resource_id == 0u) {
        jo_printf(1, 11, "Loading original resource importers...");
        return;
    }
    if (twc_runtime.diagnostics != 0u) {
        const volatile TwcResourceEvidence *record = &twc_resource_records[twc_runtime.resource_id - 1u];
        jo_printf(1, 4, "TECMO WORLD CUP 98 / R03");
        jo_printf(1, 6, "Original resource: %s", resources[twc_runtime.resource_id - 1u].filename);
        jo_printf(1, 8, "File: %u bytes  FNV %08X", record->logical_bytes, record->actual_fnv1a32);
        jo_printf(1, 10, "Original palette + texture imports");
        jo_printf(1, 11, "Native calls: %u  Copy calls: %u",
                  twc_import_evidence.palette_calls_completed + twc_import_evidence.texture_calls_completed,
                  twc_import_evidence.bridge_copies_completed);
        jo_printf(1, 13, "256 colors / %u texture planes", record->texture_count);
        jo_printf(1, 14, "VRAM bytes: %u  Checks: %02X", record->pixel_bytes, record->verify_mask);
        jo_printf(1, 16, "CD sectors: %u bytes / %u files", twc_runtime.cd_physical_bytes, twc_runtime.cd_files);
        jo_printf(1, 18, "Native CD: %s  error %08X",
                  twc_cd_smoke.passed != 0u ? "PASS" : "PENDING/FAIL", twc_cd_smoke.backend.code);
        jo_printf(1, 19, "Commands %u  sectors %u  batches %u",
                  twc_cd_smoke.backend.commands, twc_cd_smoke.backend.sectors_read, twc_cd_smoke.backend.batches);
        jo_printf(1, 21, "Original game loop not entered");
        jo_printf(1, 23, "B: image / info   START: CD player");
    }
}

static void stop_with_error(TwcU32 code)
{
    twc_runtime.error = code;
    twc_runtime.phase = TWC_PHASE_ERROR;
    update_cd_stats();
    draw_hud();
}

static void request_resource(TwcU32 id, int manual)
{
    twc_runtime.pending_id = id;
    ++twc_runtime.transition_requests;
    if (manual)
        ++twc_runtime.manual_transitions;
    else
        ++twc_runtime.auto_transitions;
    twc_runtime.phase_frame = 0u;
    twc_runtime.phase = twc_runtime.resource_id == 0u ? TWC_PHASE_BLACK : TWC_PHASE_FADE_OUT;
}

static void load_resource(void)
{
    const TwcResourceSpec *spec = &resources[twc_runtime.pending_id - 1u];
    volatile TwcResourceEvidence *record = &twc_resource_records[twc_runtime.pending_id - 1u];
    int length = 0;
    int imported;
    char *data;
    twc_runtime.phase = TWC_PHASE_LOADING;
    data = jo_fs_read_file(spec->filename, &length);
    if (data == JO_NULL) {
        stop_with_error(20u);
        return;
    }
    twc_runtime.resident_cpu_resource_bytes = length > 0 ? (TwcU32)length : 0u;
    imported = twc_import_resource((const unsigned char *)data, (TwcU32)length,
                                   spec, &resource_palette, record);
    jo_free(data);
    twc_runtime.resident_cpu_resource_bytes = 0u;
    twc_runtime.logical_bytes_loaded += length > 0 ? (TwcU32)length : 0u;
    twc_runtime.last_logical_bytes = length > 0 ? (TwcU32)length : 0u;
    twc_runtime.last_fnv1a32 = record->actual_fnv1a32;
    update_cd_stats();
    if (!imported) {
        stop_with_error(twc_import_evidence.error);
        return;
    }
    twc_runtime.resource_id = spec->id;
    twc_runtime.completed_resource_mask |= spec->id == 1u ? 1u : 2u;
    ++twc_runtime.resources_completed;
    twc_runtime.texture_count = record->texture_count;
    twc_runtime.phase = TWC_PHASE_FADE_IN;
    twc_runtime.phase_frame = 0u;
    twc_runtime.held_frames = 0u;
    draw_hud();
}

static void draw_resource(void)
{
    jo_sprite_set_palette(resource_palette.id);
    jo_sprite_change_sprite_scale_fixed(32768); /* 1/2, no floating point. */
    if (twc_runtime.resource_id == 1u) {
        jo_sprite_draw3D(0, 0, 0, 100);
    } else if (twc_runtime.resource_id == 2u) {
        /* Original 704x448 artwork: TL, TR, BL, BR, not animation frames. */
        /* Center-relative coordinates avoid the top-left helper's unscaled
         * half-width adjustment when the sprite scale differs from one. */
        jo_sprite_draw3D(0, -88, -56, 100);
        jo_sprite_draw3D(1, 88, -56, 100);
        jo_sprite_draw3D(2, -88, 56, 100);
        jo_sprite_draw3D(3, 88, 56, 100);
    }
    jo_sprite_restore_sprite_scale();
}

static void set_brightness(int shade)
{
    if (twc_runtime.diagnostics != 0u && shade > -192)
        shade = -192;
    twc_runtime.brightness_signed = (TwcU32)shade;
    if (shade == 0)
        jo_disable_screen_color_filter(JO_SPRITE_SCREEN);
    else
        jo_set_screen_color_filter_a(JO_SPRITE_SCREEN, (short)shade, (short)shade, (short)shade);
}

static void tick(void)
{
    TwcU32 down = 0u, held = 0u;
    ++twc_runtime.frame;
    if (jo_is_pad1_key_down(JO_KEY_A)) down |= JO_KEY_A;
    if (jo_is_pad1_key_down(JO_KEY_B)) down |= JO_KEY_B;
    if (jo_is_pad1_key_down(JO_KEY_START)) down |= JO_KEY_START;
    if (jo_is_pad1_key_pressed(JO_KEY_A)) held |= JO_KEY_A;
    if (jo_is_pad1_key_pressed(JO_KEY_B)) held |= JO_KEY_B;
    if (jo_is_pad1_key_pressed(JO_KEY_START)) held |= JO_KEY_START;
    twc_runtime.keys_down = down;
    twc_runtime.keys_held = held;
    if ((down & JO_KEY_START) != 0u)
        jo_core_exit_to_multiplayer();
    if ((down & JO_KEY_B) != 0u) {
        twc_runtime.diagnostics ^= 1u;
        draw_hud();
    }
    /* This separate ownership-transfer probe deliberately has no A reload.
     * No Jo file API may run after the native backend takes the CD selector. */

    switch (twc_runtime.phase) {
    case TWC_PHASE_BOOT:
        if (twc_runtime.frame >= 30u) {
            if (!twc_import_init()) {
                stop_with_error(twc_import_evidence.error);
                break;
            }
            twc_runtime.logical_bytes_loaded = TWC_PAL_CODE_BYTES + TWC_TEX_CODE_BYTES;
            jo_create_palette(&resource_palette);
            request_resource(1u, 0);
        }
        break;
    case TWC_PHASE_BLACK:
        set_brightness(-255);
        /* No VDP1 drawing for four complete frames before texture reuse. */
        if (++twc_runtime.phase_frame >= 4u)
            load_resource();
        break;
    case TWC_PHASE_FADE_IN:
        set_brightness(-255 + (int)twc_runtime.phase_frame * 8);
        draw_resource();
        if (++twc_runtime.phase_frame >= 32u) {
            twc_runtime.phase = TWC_PHASE_HOLD;
            twc_runtime.phase_frame = 0u;
        }
        break;
    case TWC_PHASE_HOLD:
        set_brightness(0);
        draw_resource();
        ++twc_runtime.held_frames;
        if (twc_runtime.resource_id == 1u && twc_runtime.held_frames >= 180u)
            request_resource(2u, 0);
        else if (twc_runtime.resource_id == 2u && twc_runtime.held_frames >= 30u &&
                 twc_cd_smoke.attempts == 0u) {
            twc_cd_smoke_run(twc_runtime.frame, twc_runtime.cd_files, twc_runtime.cd_physical_bytes);
            draw_hud();
        }
        break;
    case TWC_PHASE_FADE_OUT:
        set_brightness(-(int)twc_runtime.phase_frame * 8);
        draw_resource();
        if (++twc_runtime.phase_frame >= 32u) {
            twc_runtime.phase = TWC_PHASE_BLACK;
            twc_runtime.phase_frame = 0u;
        }
        break;
    default:
        break;
    }
}

void jo_main(void)
{
    jo_core_init(JO_COLOR_Black);
    jo_fs_get_read_stats(JO_NULL, JO_NULL, JO_NULL, true);
    set_brightness(-255);
    draw_hud();
    jo_core_add_callback(tick);
    jo_core_run();
}
