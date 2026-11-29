#include "twc_stv_clock.h"

typedef char twc_clock_requires_u32[(sizeof(unsigned int) == 4) ? 1 : -1];

unsigned int twc_stv_clock_advance(volatile unsigned int *fraction,
                                    volatile unsigned int *counter)
{
    unsigned int old_fraction = *fraction;
    unsigned int next_fraction = old_fraction + TWC_STV_NTSC_CLOCK_INCREMENT;
    *fraction = next_fraction;
    /* ADDV has a positive second operand, so only a nonnegative first operand
     * becoming negative can set T. Unsigned wrap on its own is not this event.
     */
    if ((~old_fraction & next_fraction & 0x80000000u) != 0) {
        unsigned int old_counter = *counter;
        *counter = old_counter > 0xfffffffcu ? 0xffffffffu : old_counter + 3u;
        return 1;
    }
    return 0;
}
