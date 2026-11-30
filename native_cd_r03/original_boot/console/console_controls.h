#ifndef TWC_CONSOLE_CONTROLS_H
#define TWC_CONSOLE_CONTROLS_H

#include "twc_console.h"

enum {
    TWC_CONSOLE_PAUSE = 4,
    TWC_CONSOLE_RETURNING = 5,
    TWC_CONSOLE_ACTION_PAUSE = 7,
    TWC_CONSOLE_ACTION_RESUME = 8,
    TWC_CONSOLE_ACTION_RETURN = 9,
    TWC_CONSOLE_ACTION_BIOS = 10
};

typedef struct TwcConsoleControlsState {
    TwcConsoleU32 last_keys;
    TwcConsoleU32 chord_latched;
    TwcConsoleU32 timing_active;
    TwcConsoleU32 pauses;
    TwcConsoleU32 resumes;
    TwcConsoleU32 returns;
    TwcConsoleU32 bios_exits;
    TwcConsoleU32 pause_players;
} TwcConsoleControlsState;

typedef char TwcConsoleControlsSize[(sizeof(TwcConsoleControlsState) == 32u) ? 1 : -1];
extern volatile TwcConsoleControlsState twc_console_controls_state;

/* Main-loop boundary, outside all cooperative task frames. */
void twc_console_scheduler(void);
/* Call only after a real native688 command succeeds. */
void twc_console_controls_timing(unsigned command);
void twc_console_abort_task(void);
void twc_console_title_tail(void) __attribute__((noreturn));

/* Native renderer: no CD or transient title-overlay calls while paused. */
void twc_console_pause_begin(void);
void twc_console_pause_draw(unsigned selected);
void twc_console_pause_end(void);

#endif
