#include "twc_start_edges.h"

/* START is the audited 0x0800 bit in each original active-high game word.
 * This first bounded adapter deliberately leaves A/B/C/direction histories
 * and coin/start accounting to their existing paths.
 */
#ifdef TWC_START_EDGES_HOST_TEST
extern volatile unsigned char twc_test_private_window[0x300];
extern volatile unsigned int twc_test_game_edges;
extern unsigned int twc_test_sr;
#define SYSTEM_PRESS_LOW twc_test_private_window[0x12d]
#define GAME_EDGES twc_test_game_edges
static unsigned irq_lock(void)
{ unsigned sr=twc_test_sr; twc_test_sr |= 0xf0u; return sr; }
static void irq_restore(unsigned sr) { twc_test_sr=sr; }
#else
#define SYSTEM_PRESS_LOW (*(const volatile unsigned char *)0x06003e2du)
#define GAME_EDGES (*(volatile unsigned int *)0x06077f6cu)
static unsigned irq_lock(void)
{
    unsigned sr;
    __asm__ volatile ("stc sr,%0\n\tmov %0,r0\n\tor #0xf0,r0\n\tldc r0,sr"
                      : "=&r" (sr) : : "r0", "memory");
    return sr;
}
static void irq_restore(unsigned sr)
{ __asm__ volatile ("ldc %0,sr" : : "r" (sr) : "memory"); }
#endif

void twc_start_edges_latch(void)
{
    /* Native record(w,0x128,current) replaces its press word on EVERY tick,
       including a busy pad sample, unlike a potentially stale SGL record. */
    twc_pending_start_edges |= SYSTEM_PRESS_LOW & 0x30u;
}

void twc_start_edges_consume(void)
{
    unsigned sr=irq_lock();
    unsigned bits=twc_pending_start_edges;
    /* SGL decodes the native shadow before this tick's physical poll.  Clear
       its START bits so a delayed copy of an already delivered physical
       transition cannot be delivered again after acknowledgement. */
    GAME_EDGES = (GAME_EDGES & ~0x08000800u) |
                 ((bits & 0x10u) << 23) | ((bits & 0x20u) << 6);
    twc_pending_start_edges=0;
    irq_restore(sr);
}
