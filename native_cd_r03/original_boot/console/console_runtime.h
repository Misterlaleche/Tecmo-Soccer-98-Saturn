#ifndef TWC_CONSOLE_RUNTIME_H
#define TWC_CONSOLE_RUNTIME_H

typedef struct TwcConsoleRuntimeState {
    unsigned active, paused, shows, ticks;
    unsigned start_bytes, loading_scope, done, total;
} TwcConsoleRuntimeState;

enum {
    TWC_LOADING_NONE,
    TWC_LOADING_BOOT,
    TWC_LOADING_MATCH
};
extern volatile TwcConsoleRuntimeState twc_console_runtime_state;

void twc_console_runtime_tick(void);
void twc_console_loading_begin(void);
void twc_console_loading_mode(unsigned mode);
void twc_console_loading_view(unsigned x,unsigned width,unsigned y,unsigned height,unsigned frames);
unsigned twc_console_join_poll(void);
void twc_console_pause_begin(void);
void twc_console_pause_draw(unsigned selected);
void twc_console_pause_end(void);

#endif
