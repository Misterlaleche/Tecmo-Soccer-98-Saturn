#include "twc_console.h"

extern TwcConsoleU32 console_overlay_bss_start, console_overlay_bss_end;

/* Every load replaces code/data; reset transient state as well. This never
 * clears the persistent gateway/configuration state in original high RAM. */
int __attribute__((section(".text.entry")))
twc_console_overlay_entry(unsigned mode, unsigned players)
{
    TwcConsoleU32 *p = &console_overlay_bss_start;
    while (p < &console_overlay_bss_end) *p++ = 0;
    return twc_console_overlay(mode, players);
}
