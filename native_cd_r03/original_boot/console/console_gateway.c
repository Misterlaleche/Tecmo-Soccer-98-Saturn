#include "twc_console.h"

/* These two primitives may be supplied by a host MMIO/EPR boundary model.
 * Production retains direct volatile accesses and the original SH-2 ABI. */
#ifndef TWC_CONSOLE_R8
#define TWC_CONSOLE_R8(a) (*(volatile TwcConsoleU8 *)(a))
#define TWC_CONSOLE_R16(a) (*(volatile TwcConsoleU16 *)(a))
#define TWC_CONSOLE_R32(a) (*(volatile TwcConsoleU32 *)(a))
#endif
#ifndef TWC_CONSOLE_EPR
#define TWC_CONSOLE_EPR(type, address) ((type)(address))
#endif

extern unsigned twc_console_call_ui(unsigned mode, unsigned players);
extern void twc_console_fault(unsigned code, unsigned detail)
    __attribute__((noreturn));

typedef void (*ConsoleVoid)(void);
typedef void (*ConsolePrompt)(unsigned, unsigned);
typedef void (*ConsoleQueue)(void *);
typedef int (*ConsoleStart)(unsigned);
typedef int (*ConsoleScene)(void);

enum {
    CONSOLE_BOOT = 1,
    CONSOLE_ATTRACT_START = 2,
    CONSOLE_MENU_OPEN = 3,
    CONSOLE_MENU_CANCEL = 4,
    CONSOLE_NEW_GAME = 5,
    CONSOLE_GAME_RETURN = 6
};

/* last_action is changed only at these boundaries, never by neutral polls.
 * menu_opens counts entered menus; new_games counts fully accepted masks;
 * scene_returns counts completed calls to the original game controller.
 * module_loads/save/load/CRT counters belong to their respective modules. */
static volatile TwcConsoleState *console_state(void)
{
    volatile TwcConsoleState *s = TWC_CONSOLE_STATE;
    if (s->magic != TWC_CONSOLE_MAGIC || s->version != TWC_CONSOLE_ABI)
        twc_console_fault(0xc8010001u, s->version);
    return s;
}

void twc_console_boot(void)
{
    volatile TwcConsoleState *s = TWC_CONSOLE_STATE;
    volatile TwcConsoleU8 *bytes = (volatile TwcConsoleU8 *)s;
    unsigned i, result;
    for (i = 0; i < sizeof(*s); ++i) bytes[i] = 0;
    s->magic = TWC_CONSOLE_MAGIC;
    s->version = TWC_CONSOLE_ABI;
    result = twc_console_call_ui(0u, 0u);
    if (result != 0u) twc_console_fault(0xc8010004u, result);
    s->last_action = CONSOLE_BOOT;
}

int twc_console_poll(void)
{
    volatile TwcConsoleState *s = console_state();
    unsigned scene, players, result, player;
    int started;

    /* Preserve the original queue acknowledgement without generating coins. */
    if (TWC_CONSOLE_R8(0x06079304u)) {
        TWC_CONSOLE_R8(0x06079304u) = 0;
        TWC_CONSOLE_R8(0x06079305u) = 0;
        TWC_CONSOLE_EPR(ConsoleQueue, TWC_CONSOLE_R32(0x06003d6cu))(
            (void *)0x06079304u);
    }
    scene = TWC_CONSOLE_R8(0x060792a5u);
    TWC_CONSOLE_EPR(ConsolePrompt, 0x06008daau)(scene == 1u ? 2u : 0u, 0u);
    players = (TWC_CONSOLE_R16(0x06077f6cu) & 0x0800u) ? 1u : 0u;
    if (TWC_CONSOLE_R16(0x06077f6eu) & 0x0800u) players |= 2u;

    if (scene != 1u) {
        if (!players) return 0;
        s->requested_players = (TwcConsoleU8)players;
        s->auto_open = 1;
        s->last_action = CONSOLE_ATTRACT_START;
        return 1; /* Let the attract scene finish its original cleanup. */
    }
    if (s->auto_open) {
        if (s->requested_players == 0u || s->requested_players > 3u)
            twc_console_fault(0xc8010001u, s->requested_players);
        players |= s->requested_players;
    }
    if (!players) return 0;
    s->auto_open = 0;
    s->requested_players = (TwcConsoleU8)players;
    s->screen = TWC_CONSOLE_MENU;
    ++s->menu_opens;
    s->last_action = CONSOLE_MENU_OPEN;
    TWC_CONSOLE_EPR(ConsoleVoid, 0x0605d3ccu)();
    result = twc_console_call_ui(1u, players);
    if (result > 3u) twc_console_fault(0xc8010002u, result);
    s->screen = TWC_CONSOLE_GAME;
    if (result == 0u) {
        s->last_action = CONSOLE_MENU_CANCEL;
        return 0;
    }
    /* The UI returns before any native start transaction. Publish the mask
     * only after every requested player succeeds; an error is terminal. */
    for (player = 0; player < 2u; ++player) {
        if (result & (1u << player)) {
            started = TWC_CONSOLE_EPR(ConsoleStart, TWC_CONSOLE_R32(0x06003d64u))(player);
            if (started != 1) twc_console_fault(0xc8010003u, (unsigned)started);
        }
    }
    TWC_CONSOLE_R16(0x06097148u) = (TwcConsoleU16)result;
    s->requested_players = (TwcConsoleU8)result;
    ++s->new_games;
    s->last_action = CONSOLE_NEW_GAME;
    return 1;
}

unsigned twc_console_dispatch(void)
{
    volatile TwcConsoleState *s = console_state();
    unsigned selected;
    int result;
    if (TWC_CONSOLE_R8(0x060792a5u) != 1u) {
        s->auto_open = 1;
        if (TWC_CONSOLE_EPR(ConsoleScene, 0x06006bccu)() != 1) {
            s->auto_open = 0;
            s->screen = TWC_CONSOLE_GAME;
            return 0x060057a6u;
        }
    }
    selected = TWC_CONSOLE_R16(0x06097148u);
    if (selected == 0u || selected > 3u)
        twc_console_fault(0xc8010001u, selected);
    result = TWC_CONSOLE_EPR(ConsoleScene, 0x06005a88u)();
    ++s->scene_returns;
    s->last_action = CONSOLE_GAME_RETURN;
    return (TwcConsoleS8)result == 1 ? 0x06005878u : 0x060057a6u;
}
