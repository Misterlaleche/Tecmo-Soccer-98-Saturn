#include "twc_console.h"
#include "console_storage.h"

/* Native accesses are replaceable only at the host hardware boundary. */
#ifndef TWC_CONSOLE_R8
#define TWC_CONSOLE_R8(a) (*(volatile TwcConsoleU8 *)(a))
#define TWC_CONSOLE_R16(a) (*(volatile TwcConsoleU16 *)(a))
#endif
#ifndef TWC_CONSOLE_EPR
#define TWC_CONSOLE_EPR(type, address) ((type)(address))
#endif

typedef void (*UiVoid)(void);
typedef void (*UiYield)(unsigned);
typedef void (*UiPrint)(const char *, unsigned, unsigned);
typedef void (*UiClear)(unsigned, unsigned, unsigned, unsigned);
typedef struct UiInput { unsigned direction, repeat; } UiInput;

enum {
    UI_B = 0x0100u, UI_A = 0x0400u, UI_START = 0x0800u,
    UI_UP = 0x1000u, UI_DOWN = 0x2000u, UI_LEFT = 0x4000u, UI_RIGHT = 0x8000u,
    UI_CONFIRM = UI_A | UI_START, UI_DIRECTIONS = 0xf000u
};

static void yield_frame(void)
{ TWC_CONSOLE_EPR(UiYield, 0x06005634u)(1u); }

static void print(const char *text, unsigned x, unsigned y)
{ TWC_CONSOLE_EPR(UiPrint, 0x0603e110u)(text, x, y); }

static void clear(unsigned y, unsigned height)
{
    TWC_CONSOLE_EPR(UiClear, 0x06009f58u)(0u, y, 88u, height);
    /* The original clear starts DMA; wait before CPU glyph writes reuse it. */
    TWC_CONSOLE_EPR(UiVoid, 0x0605d3ccu)();
}

static unsigned width(const char *text)
{
    unsigned count = 0, c;
    while ((c = (TwcConsoleU8)*text++) != 0u) {
        count += (TWC_CONSOLE_R16(0x06070ad4u + (c - 32u) * 8u) & 0x8000u) ? 1u : 2u;
    }
    return count;
}

static void center(const char *text, unsigned y)
{
    unsigned cells = width(text);
    print(text, cells < 88u ? (88u - cells) >> 1 : 0u, y);
}

static unsigned buttons(unsigned players, unsigned address)
{
    unsigned keys = 0;
    if (players & 1u) keys = TWC_CONSOLE_R16(address);
    if (players & 2u) keys |= TWC_CONSOLE_R16(address + 2u);
    return keys;
}

static void release_actions(unsigned players)
{
    /* Always yield once: the original snapshot can predate the CD load. */
    do { yield_frame(); }
    while (buttons(players, 0x06077f68u) & (UI_CONFIRM | UI_B));
}

static unsigned next_keys(unsigned players, UiInput *input)
{
    unsigned pressed, held;
    yield_frame();
    pressed = buttons(players, 0x06077f6cu);
    held = buttons(players, 0x06077f68u) & UI_DIRECTIONS;
    if (held != input->direction) {
        input->direction = held;
        input->repeat = 18u;
    } else if (held) {
        if (input->repeat) --input->repeat;
        else { pressed |= held; input->repeat = 4u; }
    }
    return pressed;
}

static void read_preferences(TwcConsolePreferences *p)
{
    volatile TwcConsoleState *s = TWC_CONSOLE_STATE;
    unsigned i;
    for (i = 0; i < 8u; ++i) p->config[i] = s->config[i];
    p->x = s->x; p->y = s->y;
}

static void copy_preferences(TwcConsolePreferences *to, const TwcConsolePreferences *from)
{
    unsigned i;
    for (i = 0; i < 8u; ++i) to->config[i] = from->config[i];
    to->x = from->x; to->y = from->y;
}

static void preview(const TwcConsolePreferences *p)
{
    /* The resident VBlank publisher owns all hardware transformations. */
    TWC_CONSOLE_STATE->x = p->x;
    TWC_CONSOLE_STATE->y = p->y;
}

static void publish(const TwcConsolePreferences *p)
{
    volatile TwcConsoleState *s = TWC_CONSOLE_STATE;
    unsigned i;
    for (i = 0; i < 8u; ++i) {
        s->config[i] = p->config[i];
        TWC_CONSOLE_R8(0x06003e9eu + i) = p->config[i];
    }
    preview(p);
}

static unsigned move_row(unsigned row, unsigned rows, unsigned keys)
{
    if ((keys & (UI_UP | UI_DOWN)) == UI_UP) return row ? row - 1u : rows - 1u;
    if ((keys & (UI_UP | UI_DOWN)) == UI_DOWN) return row + 1u == rows ? 0u : row + 1u;
    return row;
}

static void draw_menu(unsigned selected, int saved)
{
    TWC_CONSOLE_STATE->screen = TWC_CONSOLE_MENU;
    clear(38u, 18u);
    center("New Game", 38u);
    center("Options", 41u);
    print(">", 32u, selected ? 41u : 38u);
    if (saved) center("Settings saved", 48u);
    else if (TWC_CONSOLE_STATE->load_status < 0)
        center("Settings load failed; defaults are active", 48u);
    center("A/Start: Select   B: Back", 52u);
}

static void error_code(int error, unsigned y)
{
    static const char hex[] = "0123456789ABCDEF";
    char text[11];
    unsigned i, value = (unsigned)error;
    text[0] = '0'; text[1] = 'x'; text[10] = 0;
    for (i = 0; i < 8u; ++i) {
        text[2u + i] = hex[value >> 28];
        value <<= 4;
    }
    center(text, y);
}

static void draw_options(const TwcConsolePreferences *p, unsigned selected,
                         const char *message, int error)
{
    static const char *const labels[7] = {
        "Difficulty", "Play Time", "Extra Time / V-Goal", "Penalty Shootout",
        "CRT Adjust", "Default", "Save & Exit"
    };
    static const TwcConsoleU8 rows[7] = {14, 18, 22, 26, 32, 36, 40};
    static const char *const difficulty[4] = {"Easy", "Normal", "Hard", "Very Hard"};
    static const char *const times[4] = {"60 sec", "90 sec", "120 sec", "150 sec"};
    static const char *const extra[3] = {"Off", "30 sec", "60 sec"};
    static const char *const penalties[3] = {"Off", "Sudden Death", "5 Kick & SD"};
    unsigned i;
    TWC_CONSOLE_STATE->screen = TWC_CONSOLE_OPTIONS;
    clear(0u, 56u);
    center("Options", 4u);
    center("Game Test Mode", 8u);
    for (i = 0; i < 7u; ++i) print(labels[i], 8u, rows[i]);
    print(difficulty[p->config[0]], 52u, rows[0]);
    print(times[p->config[1]], 52u, rows[1]);
    print(extra[p->config[4]], 52u, rows[2]);
    print(penalties[p->config[5]], 52u, rows[3]);
    print(">", 4u, rows[selected]);
    if (error) {
        if (error == -(TWC_CONSOLE_STORAGE_DRIVER_ERROR_BASE + 4))
            center("Save failed: internal memory is full", 44u);
        else if (error == TWC_CONSOLE_STORAGE_FOREIGN_FILE)
            center("Save failed: another file uses this name", 44u);
        else center("Save failed. Changes were not saved", 44u);
        error_code(error, 46u);
    } else if (message) center(message, 44u);
    center("Left/Right: Change   A/Start: Select", 50u);
    center("B: Cancel", 53u);
}

static void offset_text(int value, unsigned x, unsigned y)
{
    char text[4];
    unsigned magnitude = value < 0 ? (unsigned)-value : (unsigned)value;
    text[0] = value < 0 ? '-' : '+';
    text[1] = magnitude >= 10u ? '1' : '0';
    text[2] = (char)('0' + (magnitude >= 10u ? magnitude - 10u : magnitude));
    text[3] = 0;
    print(text, x, y);
}

static void draw_crt(const TwcConsolePreferences *p)
{
    unsigned y;
    TWC_CONSOLE_STATE->screen = TWC_CONSOLE_CRT;
    clear(0u, 56u);
    print("------------------------------------------", 2u, 2u);
    print("------------------------------------------", 2u, 52u);
    for (y = 4u; y < 52u; y += 2u) {
        print("|", 2u, y);
        print("|", 85u, y);
    }
    center("CRT Adjust", 6u);
    center("D-Pad: Center the image", 10u);
    print("+", 43u, 27u);
    print("Horizontal", 20u, 38u); offset_text(p->x, 44u, 38u);
    print("Vertical", 20u, 42u); offset_text(p->y, 44u, 42u);
    center("A/Start: Accept   B: Cancel", 48u);
}

static void adjust_crt(TwcConsolePreferences *draft, unsigned players)
{
    UiInput input = {0, 0};
    int old_x = draft->x, old_y = draft->y;
    unsigned keys;
    draw_crt(draft);
    release_actions(players);
    for (;;) {
        keys = next_keys(players, &input);
        if (keys & UI_B) {
            draft->x = (TwcConsoleS8)old_x;
            draft->y = (TwcConsoleS8)old_y;
            preview(draft);
            return;
        }
        if (keys & UI_CONFIRM) return;
        if ((keys & (UI_LEFT | UI_RIGHT)) == UI_LEFT && draft->x > TWC_CONSOLE_CRT_MIN) --draft->x;
        if ((keys & (UI_LEFT | UI_RIGHT)) == UI_RIGHT && draft->x < TWC_CONSOLE_CRT_MAX) ++draft->x;
        if ((keys & (UI_UP | UI_DOWN)) == UI_UP && draft->y > TWC_CONSOLE_CRT_MIN) --draft->y;
        if ((keys & (UI_UP | UI_DOWN)) == UI_DOWN && draft->y < TWC_CONSOLE_CRT_MAX) ++draft->y;
        if (keys & UI_DIRECTIONS) {
            preview(draft);
            draw_crt(draft);
        }
    }
}

static int options(unsigned players)
{
    static const TwcConsoleU8 indexes[4] = {0, 1, 4, 5};
    static const TwcConsoleU8 counts[4] = {4, 4, 3, 3};
    TwcConsolePreferences applied, draft;
    UiInput input = {0, 0};
    unsigned selected = 0, next, keys, index, value;
    int error = 0;
    const char *message = 0;
    read_preferences(&applied);
    copy_preferences(&draft, &applied);
    draw_options(&draft, selected, 0, 0);
    release_actions(players);
    for (;;) {
        keys = next_keys(players, &input);
        if (keys & UI_B) {
            preview(&applied);
            TWC_CONSOLE_STATE->screen = TWC_CONSOLE_MENU;
            clear(0u, 56u);
            return 0;
        }
        next = move_row(selected, 7u, keys);
        if (next != selected) {
            selected = next; error = 0; message = 0;
        } else if (selected < 4u && (keys & (UI_LEFT | UI_RIGHT | UI_CONFIRM))) {
            index = indexes[selected]; value = draft.config[index];
            if (keys & UI_LEFT) value = value ? value - 1u : counts[selected] - 1u;
            else value = value + 1u == counts[selected] ? 0u : value + 1u;
            draft.config[index] = (TwcConsoleU8)value;
            error = 0; message = 0;
        } else if (keys & UI_CONFIRM) {
            error = 0;
            if (selected == 4u) {
                adjust_crt(&draft, players);
                release_actions(players);
            } else if (selected == 5u) {
                twc_console_defaults(&draft);
                preview(&draft);
                message = "Defaults selected. Save & Exit to keep";
                release_actions(players);
            } else if (selected == 6u) {
                draw_options(&draft, selected, "Saving settings...", 0);
                yield_frame();
                error = twc_console_storage_save(&draft);
                TWC_CONSOLE_STATE->save_status = error;
                if (error == 0) {
                    ++TWC_CONSOLE_STATE->save_writes;
                    publish(&draft);
                    TWC_CONSOLE_EPR(UiVoid, 0x0600506au)();
                    TWC_CONSOLE_STATE->screen = TWC_CONSOLE_MENU;
                    clear(0u, 56u);
                    return 1;
                }
                release_actions(players);
            }
        } else continue;
        draw_options(&draft, selected, message, error);
    }
}

int twc_console_overlay(unsigned mode, unsigned players)
{
    volatile TwcConsoleState *s = TWC_CONSOLE_STATE;
    TwcConsolePreferences p;
    UiInput input = {0, 0};
    unsigned selected = 0, next, keys, result = 0, style;
    int saved = 0, status;
    if (mode == 0u) {
        twc_console_defaults(&p);
        status = twc_console_storage_load(&p);
        if (status == 0 && !twc_console_preferences_valid(&p))
            status = TWC_CONSOLE_STORAGE_BAD_PACKET;
        if (status != 0) twc_console_defaults(&p);
        s->load_status = status;
        publish(&p);
        /* Original startup calls506a afterwards; video is not ready here. */
        return 0;
    }
    if (mode != 1u || players == 0u || players > 3u) return -1;
    read_preferences(&p);
    if (!twc_console_preferences_valid(&p)) return -2;
    style = TWC_CONSOLE_R16(0x06096240u);
    TWC_CONSOLE_R16(0x06096240u) = 0;
    draw_menu(selected, 0);
    release_actions(players);
    for (;;) {
        keys = next_keys(players, &input);
        if (keys & UI_B) break;
        next = move_row(selected, 2u, keys);
        if (next != selected) {
            selected = next;
            draw_menu(selected, saved);
        } else if (keys & UI_CONFIRM) {
            if (selected == 0u) { result = players; break; }
            saved = options(players);
            draw_menu(selected, saved);
            release_actions(players);
            input.direction = input.repeat = 0;
        }
    }
    clear(38u, 18u);
    s->screen = TWC_CONSOLE_GAME;
    TWC_CONSOLE_R16(0x06096240u) = (TwcConsoleU16)style;
    return (int)result;
}
