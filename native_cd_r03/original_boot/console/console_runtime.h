#ifndef TWC_CONSOLE_RUNTIME_H
#define TWC_CONSOLE_RUNTIME_H

/* Preserve the 32-byte diagnostic ABI used by historical captures. Only
 * paused remains live; all other fields retain their old names/offsets as
 * reserved zero words. Native loading rendering and its hooks are retired. */
typedef struct TwcConsoleRuntimeState {
    unsigned active, paused, shows, ticks;
    unsigned start_bytes, loading_scope, done, total;
} TwcConsoleRuntimeState;

extern volatile TwcConsoleRuntimeState twc_console_runtime_state;

unsigned twc_console_join_poll(void);
void twc_console_pause_begin(void);
void twc_console_pause_draw(unsigned selected);
void twc_console_pause_end(void);

#endif
