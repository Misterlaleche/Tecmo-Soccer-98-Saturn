#include "twc_smpc.h"

/* Shared, unchanged finite SF polling contract used by handoff and sound. */
int twc_wait_smpc(void)
{
    unsigned n = 0x01000000u;
    while ((*(volatile unsigned char *)0x20100063u & 1u) && --n) { }
    return n != 0u;
}
