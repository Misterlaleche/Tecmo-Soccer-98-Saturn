#ifndef TWC_STV_BRIDGE_H
#define TWC_STV_BRIDGE_H

#include "twc_pad.h"
#include "twc_native_input.h"

typedef struct TwcStvFrameState {
    TwcPadState pad;
    unsigned int frames;
    unsigned int clock_counter;
    unsigned int last_error;
    unsigned int private_commits;
} TwcStvFrameState;

#define TWC_BRIDGE_UNSUPPORTED_SYSTEM_PROFILE (-0x6110)

/* Patch only the original INTBACK packer's verified literal629ac from
 * 20400001 to this symbol. The packer reads A/B/C/E/F at0/2/4/8/10 and remains
 * original game code. All12 bytes beginFF (neutral active-low arcade inputs).
 */
extern volatile unsigned char twc_jamma_mmio_shadow[12];

/* Initialize an explicitly fresh, volatile home-console profile, digital-pad
 * adapter, private clock and shadow. No physical Saturn backup memory writes.
 * Call once before original entry, after the private window is reserved/cleared.
 * Use the same cached window alias as the relocated game/assembly leaves.
 */
int twc_bridge_init(volatile unsigned char *window, TwcNativeInputState *input,
                    TwcStvFrameState *frame, unsigned int region_word);

/* Slot610 adapter body. A native wrapper with ordinary SH2 C ABI calls this
 * once for each original610 call. Negative errors must reach the kernel's
 * visible trap/report; successful return does not claim literal BIOS execution.
 * Input/credit/publication semantics are source-derived; physical cabinet
 * outputs and EEPROM persistence are replaced by explicit private bookkeeping.
 * frame->clock_counter is the canonical private mirror of the odd-byte32
 * counter at20180000: later640/644/688 adapters must share that exact value.
 */
int twc_bridge_tick(volatile unsigned char *window, TwcNativeInputState *input,
                    TwcStvFrameState *frame);

/* Slot664 gameplay request, serialized against IRQ updates. Returns0/1 or a
 * negative diagnostic error. The poller itself never consumes a credit.
 */
int twc_bridge_start(volatile unsigned char *window, TwcNativeInputState *input,
                     int player);

#endif
