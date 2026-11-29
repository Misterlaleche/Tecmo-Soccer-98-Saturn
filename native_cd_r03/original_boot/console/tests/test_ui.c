/* Real overlay control flow with only hardware/storage boundaries replaced.
 * Scripted frames catch stale opening START, wrong B mapping, wrong player,
 * applying before a successful save, and CRT/draft cancellation leaks. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../twc_console.h"

static unsigned char ram[0x100000];
static struct { unsigned held, pressed; } frames[1024];
static unsigned frame_count, frame_index, script_player;
static unsigned prints, clears, pending_dma, boundary_error, config_applies;
static unsigned load_calls, save_calls, save_error_visible, options_visible;
static unsigned crt_calls, crt_max_x, crt_changed;
static int load_result, save_result;
static TwcConsolePreferences loaded, written, original;
static void model_vblank(void);

static void *regptr(unsigned address)
{
    if (address < 0x06000000u || address >= 0x06100000u) abort();
    return ram + address - 0x06000000u;
}
#undef TWC_CONSOLE_STATE
#define TWC_CONSOLE_STATE ((volatile TwcConsoleState *)regptr(0x06009480u))
#define TWC_CONSOLE_R8(address) (*(volatile TwcConsoleU8 *)regptr(address))
#define TWC_CONSOLE_R16(address) (*(volatile TwcConsoleU16 *)regptr(address))

static void model_yield(unsigned count)
{
    unsigned held = 0, pressed = 0;
    model_vblank();
    if (count != 1u) boundary_error = 1;
    if (frame_index < frame_count) {
        held = frames[frame_index].held;
        pressed = frames[frame_index].pressed;
    } else if (frame_index > frame_count + 20u) {
        fprintf(stderr, "input script exhausted: frame=%u screen=%u\n",
                frame_index, TWC_CONSOLE_STATE->screen);
        abort();
    }
    ++frame_index;
    TWC_CONSOLE_R16(0x06077f68u) = script_player == 1u ? held : 0;
    TWC_CONSOLE_R16(0x06077f6au) = script_player == 2u ? held : 0;
    TWC_CONSOLE_R16(0x06077f6cu) = script_player == 1u ? pressed : 0;
    TWC_CONSOLE_R16(0x06077f6eu) = script_player == 2u ? pressed : 0;
}

static void model_print(const char *text, unsigned x, unsigned y)
{
    ++prints;
    if (x >= 88u || y >= 56u || pending_dma) boundary_error = 2;
    if (strstr(text, "Save failed")) save_error_visible = 1;
    if (strstr(text, "Game Test Mode")) options_visible = 1;
}

static void model_clear(unsigned x, unsigned y, unsigned w, unsigned h)
{
    ++clears;
    if (!w || !h || x + w > 88u || y + h > 56u) boundary_error = 3;
    pending_dma = 1;
}
static void model_dma(void) { pending_dma = 0; }

static void model_apply(void)
{
    unsigned i;
    ++config_applies;
    if (!save_calls || save_result != 0) boundary_error = 4;
    for (i = 0; i < 8; ++i)
        if (TWC_CONSOLE_R8(0x06003e9eu + i) != written.config[i] ||
            TWC_CONSOLE_STATE->config[i] != written.config[i]) boundary_error = 5;
}

static void (*epr_function(unsigned address))(void)
{
    switch (address) {
    case 0x06005634u: return (void (*)(void))model_yield;
    case 0x0603e110u: return (void (*)(void))model_print;
    case 0x06009f58u: return (void (*)(void))model_clear;
    case 0x0605d3ccu: return model_dma;
    case 0x0600506au: return model_apply;
    default: fprintf(stderr, "unexpected original function %08x\n", address); abort();
    }
}
#define TWC_CONSOLE_EPR(type, address) ((type)epr_function(address))

int twc_console_storage_load(TwcConsolePreferences *p)
{
    ++load_calls;
    if (load_result == 0) *p = loaded;
    return load_result;
}

int twc_console_storage_save(const TwcConsolePreferences *p)
{
    unsigned i;
    ++save_calls;
    /* The user's draft must not enter the live game config before durability. */
    for (i = 0; i < 8; ++i)
        if (TWC_CONSOLE_R8(0x06003e9eu + i) != original.config[i] ||
            TWC_CONSOLE_STATE->config[i] != original.config[i]) boundary_error = 6;
    if (save_result == 0) written = *p;
    return save_result;
}

static void model_vblank(void)
{
    int x = TWC_CONSOLE_STATE->x, y = TWC_CONSOLE_STATE->y;
    ++crt_calls;
    if (x < -16 || x > 16 || y < -16 || y > 16) boundary_error = 7;
    if (x > (int)crt_max_x) crt_max_x = (unsigned)x;
    if (x != original.x || y != original.y) crt_changed = 1;
}

#include "../console_ui.c"

#define CHECK(condition) do { if (!(condition)) { \
    fprintf(stderr, "%s:%d: %s\n", __func__, __LINE__, #condition); return 1; \
} } while (0)

static void add(unsigned held, unsigned pressed, unsigned count)
{
    while (count--) {
        if (frame_count >= 1024u) abort();
        frames[frame_count].held = held;
        frames[frame_count++].pressed = pressed;
        pressed = 0;
    }
}
static void tap(unsigned keys) { add(keys, keys, 1); add(0, 0, 5); }

static void publish_original(void)
{
    unsigned i;
    for (i = 0; i < 8; ++i) {
        TWC_CONSOLE_STATE->config[i] = original.config[i];
        TWC_CONSOLE_R8(0x06003e9eu + i) = original.config[i];
    }
    TWC_CONSOLE_STATE->x = original.x;
    TWC_CONSOLE_STATE->y = original.y;
}

static void reset(void)
{
    memset(ram, 0, sizeof(ram));
    memset(frames, 0, sizeof(frames));
    frame_count = frame_index = 0;
    script_player = 1;
    prints = clears = pending_dma = boundary_error = config_applies = 0;
    load_calls = save_calls = save_error_visible = options_visible = 0;
    crt_calls = crt_max_x = crt_changed = 0;
    load_result = save_result = 0;
    twc_console_defaults(&original);
    loaded = original;
    memset(&written, 0, sizeof(written));
    TWC_CONSOLE_STATE->magic = 0x54434338u;
    TWC_CONSOLE_STATE->version = 1;
    TWC_CONSOLE_STATE->screen = TWC_CONSOLE_MENU;
    TWC_CONSOLE_R16(0x06097148u) = 0xa55a;
    /* Host font model has two-cell glyphs and a one-cell space. */
    TWC_CONSOLE_R16(0x06070ad4u) = 0x8000;
    publish_original();
    add(0, 0, 5);
}

static void enter_options(void) { tap(0x2000); tap(0x0400); }
static void enter_crt(void)
{
    enter_options();
    tap(0x1000); tap(0x1000); tap(0x1000); tap(0x0400);
}

static int boot_missing(void)
{
    load_result = 1;
    TWC_CONSOLE_STATE->config[0] = 3;
    TWC_CONSOLE_STATE->x = 8;
    CHECK(twc_console_overlay(0, 0) == 0);
    CHECK(TWC_CONSOLE_STATE->config[0] == 1 && TWC_CONSOLE_STATE->x == 0);
    CHECK(TWC_CONSOLE_R8(0x06003e9eu) == 1 && TWC_CONSOLE_STATE->load_status == 1);
    CHECK(load_calls == 1 && config_applies == 0 && prints == 0 && frame_index == 0);
    return 0;
}

static int boot_load(void)
{
    loaded.config[0] = 3; loaded.config[1] = 2;
    loaded.x = -3; loaded.y = 7;
    CHECK(twc_console_overlay(0, 0) == 0);
    CHECK(TWC_CONSOLE_STATE->config[0] == 3 && TWC_CONSOLE_STATE->config[1] == 2);
    CHECK(TWC_CONSOLE_STATE->x == -3 && TWC_CONSOLE_STATE->y == 7);
    CHECK(TWC_CONSOLE_R8(0x06003e9fu) == 2 && TWC_CONSOLE_STATE->load_status == 0);
    CHECK(config_applies == 0 && prints == 0 && frame_index == 0);
    return 0;
}

static int boot_bad_packet(void)
{
    load_result = -0x7102;
    CHECK(twc_console_overlay(0, 0) == 0);
    CHECK(TWC_CONSOLE_STATE->config[0] == 1 && TWC_CONSOLE_STATE->load_status == -0x7102);
    CHECK(config_applies == 0 && frame_index == 0);
    return 0;
}

static int opening_start_is_not_new_game(void)
{
    frame_count = 0;
    TWC_CONSOLE_R16(0x06077f68u) = TWC_CONSOLE_R16(0x06077f6cu) = 0x0800;
    add(0x0800, 0x0800, 4); add(0, 0, 5); tap(0x0100);
    CHECK(twc_console_overlay(1, 1) == 0);
    CHECK(frame_index >= 10 && prints > 0 && save_calls == 0);
    return 0;
}

static int p2_new_game(void)
{
    script_player = 2;
    tap(0x0400);
    CHECK(twc_console_overlay(1, 2) == 2);
    CHECK(frame_index >= 6 && save_calls == 0 && config_applies == 0);
    return 0;
}

static int options_cancel(void)
{
    enter_options(); tap(0x8000); tap(0x0100); tap(0x0100);
    CHECK(twc_console_overlay(1, 1) == 0);
    CHECK(options_visible && save_calls == 0 && config_applies == 0);
    CHECK(TWC_CONSOLE_STATE->config[0] == 1 && TWC_CONSOLE_R8(0x06003e9eu) == 1);
    return 0;
}

static int options_save(void)
{
    enter_options(); tap(0x8000); tap(0x1000); tap(0x0400); tap(0x0100);
    CHECK(twc_console_overlay(1, 1) == 0);
    CHECK(save_calls == 1 && config_applies == 1 && written.config[0] == 2);
    CHECK(TWC_CONSOLE_STATE->config[0] == 2 && TWC_CONSOLE_R8(0x06003e9eu) == 2);
    CHECK(TWC_CONSOLE_STATE->save_status == 0 && TWC_CONSOLE_STATE->save_writes == 1);
    return 0;
}

static int save_error_does_not_apply(void)
{
    save_result = -0x7204;
    enter_options(); tap(0x8000); tap(0x1000); tap(0x0400);
    tap(0x0100); tap(0x0100);
    CHECK(twc_console_overlay(1, 1) == 0);
    CHECK(save_calls == 1 && config_applies == 0 && save_error_visible);
    CHECK(TWC_CONSOLE_STATE->config[0] == 1 && TWC_CONSOLE_R8(0x06003e9eu) == 1);
    CHECK(TWC_CONSOLE_STATE->save_status == -0x7204 && TWC_CONSOLE_STATE->save_writes == 0);
    return 0;
}

static int defaults_cancel(void)
{
    original.config[0] = 3; original.x = 5; original.y = -2;
    publish_original();
    enter_options(); tap(0x1000); tap(0x1000); tap(0x0400);
    tap(0x0100); tap(0x0100);
    CHECK(twc_console_overlay(1, 1) == 0);
    CHECK(crt_changed && TWC_CONSOLE_STATE->config[0] == 3);
    CHECK(TWC_CONSOLE_STATE->x == 5 && TWC_CONSOLE_STATE->y == -2);
    CHECK(save_calls == 0 && config_applies == 0);
    return 0;
}

static int crt_cancel(void)
{
    original.x = 2; original.y = 3; publish_original();
    enter_crt(); tap(0x8000); tap(0x2000); tap(0x0100);
    tap(0x0100); tap(0x0100);
    CHECK(twc_console_overlay(1, 1) == 0);
    CHECK(crt_changed && TWC_CONSOLE_STATE->x == 2 && TWC_CONSOLE_STATE->y == 3);
    CHECK(save_calls == 0 && config_applies == 0);
    return 0;
}

static int crt_accept_save_clamps(void)
{
    enter_crt(); add(0x8000, 0x8000, 200); add(0, 0, 5);
    tap(0x2000); tap(0x2000); tap(0x0400);
    tap(0x2000); tap(0x2000); tap(0x0400); tap(0x0100);
    CHECK(twc_console_overlay(1, 1) == 0);
    CHECK(crt_max_x == 16 && written.x == 16 && written.y == 2);
    CHECK(TWC_CONSOLE_STATE->x == 16 && TWC_CONSOLE_STATE->y == 2);
    CHECK(save_calls == 1 && config_applies == 1);
    return 0;
}

int main(int argc, char **argv)
{
    static const struct { const char *name; int (*run)(void); } cases[] = {
        {"boot_missing", boot_missing}, {"boot_load", boot_load},
        {"boot_bad_packet", boot_bad_packet},
        {"opening_start_is_not_new_game", opening_start_is_not_new_game},
        {"p2_new_game", p2_new_game}, {"options_cancel", options_cancel},
        {"options_save", options_save}, {"save_error_does_not_apply", save_error_does_not_apply},
        {"defaults_cancel", defaults_cancel}, {"crt_cancel", crt_cancel},
        {"crt_accept_save_clamps", crt_accept_save_clamps}
    };
    unsigned i;
    int result;
    if (argc != 2) return 2;
    for (i = 0; i < sizeof(cases) / sizeof(cases[0]); ++i) {
        if (strcmp(argv[1], cases[i].name) == 0) {
            reset();
            result = cases[i].run();
            if (!result && (boundary_error || TWC_CONSOLE_R16(0x06097148u) != 0xa55a)) {
                fprintf(stderr, "boundary error=%u or session mask overwritten\n", boundary_error);
                return 1;
            }
            return result;
        }
    }
    return 2;
}
