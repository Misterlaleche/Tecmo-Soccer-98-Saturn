#include "twc_timing_begin.h"

extern void twc_trap_688(unsigned command);

#ifdef TWC_TIMING_BEGIN_HOST_TEST
extern union { unsigned int alignment; unsigned char bytes[0x300]; } twc_timing_test_window;
#define WINDOW twc_timing_test_window.bytes
static void stamp(unsigned offset,unsigned value)
{
    WINDOW[offset]=(unsigned char)(value>>24);
    WINDOW[offset+1]=(unsigned char)(value>>16);
    WINDOW[offset+2]=(unsigned char)(value>>8);
    WINDOW[offset+3]=(unsigned char)value;
}
#else
#define WINDOW ((volatile unsigned char *)0x06003d00u)
static void stamp(unsigned offset,unsigned value)
{ *(volatile unsigned int *)(WINDOW+offset)=value; }
#endif

void twc_timing_begin(unsigned command)
{
    unsigned index=command-0x10u;
    /* Match backup_base's current-operation error semantics explicitly. */
    twc_timing_backup_error=WINDOW[0x50] ? 0x63c1u : 0u;
    if(twc_timing_backup_error) { twc_trap_688(command); return; }
    if(command==0) index=4u;
    else if(index>1u) { twc_trap_688(command); return; }
    /* One aligned read of the canonical VBlank-owned counter. Its original
       BIOS clock units are retained; no conversion or guessed time is used. */
    stamp(0x230u+4u*index,twc_timing_clock);
    WINDOW[0x53]=1;
}
