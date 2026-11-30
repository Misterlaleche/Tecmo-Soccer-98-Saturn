#ifndef TWC_CONSOLE_RUNTIME_H
#define TWC_CONSOLE_RUNTIME_H

typedef struct TwcConsoleRuntimeState {
    unsigned active, paused, shows, ticks;
    unsigned start_bytes, sequence, done, total;
} TwcConsoleRuntimeState;
extern volatile TwcConsoleRuntimeState twc_console_runtime_state;

void twc_console_runtime_tick(void);
void twc_console_loading_begin(void);
unsigned twc_console_join_poll(void);
void twc_console_pause_begin(void);
void twc_console_pause_draw(unsigned selected);
void twc_console_pause_end(void);

#endif
