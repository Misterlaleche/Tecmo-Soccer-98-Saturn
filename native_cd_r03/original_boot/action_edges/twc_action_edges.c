#include "twc_action_edges.h"

#define ACTION_MASK 0x0f000f00u

#ifdef TWC_START_EDGES_HOST_TEST
extern volatile unsigned char twc_test_private_window[0x300];
extern volatile unsigned int twc_test_game_edges;
extern unsigned int twc_test_sr;
#define GAME_EDGES twc_test_game_edges
static unsigned player_press(unsigned player)
{
    unsigned offset = 0x10cu + player * 8u;
    return ((unsigned)twc_test_private_window[offset] << 8) |
           twc_test_private_window[offset + 1u];
}
static unsigned irq_lock(void)
{ unsigned sr = twc_test_sr; twc_test_sr |= 0xf0u; return sr; }
static void irq_restore(unsigned sr) { twc_test_sr = sr; }
#else
#define GAME_EDGES (*(volatile unsigned int *)0x06077f6cu)
static unsigned player_press(unsigned player)
{
    /* Aligned native big-endian words, refreshed by the successful native
     * input poll before this producer. Directions are discarded below. */
    return ((const volatile unsigned short *)0x06003e0cu)[player * 4u];
}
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
    unsigned p1 = player_press(0);
    unsigned p2 = player_press(1);
    unsigned packed = (p1 << 16) | p2;
    /* Private player bits: A1, B2, C4, START0400. Original game bits:
     * A0400, B0100, C0200, START0800. Transform both players in parallel. */
    twc_pending_start_edges |= ((packed & 0x00010001u) << 10) |
                               ((packed & 0x00060006u) << 7) |
                               ((packed & 0x04000400u) << 1);
}

void twc_start_edges_consume(void)
{
    unsigned sr = irq_lock();
    unsigned edges = twc_pending_start_edges;
    unsigned original = GAME_EDGES;
    /* Replacing the selected bits suppresses an old SGL packet after the
     * same transition has already been delivered through this adapter. */
    GAME_EDGES = original ^ ((original ^ edges) & ACTION_MASK);
    twc_pending_start_edges = 0;
    irq_restore(sr);
}

/* ELF identity only: same producer address, no extra code or BSS. */
void twc_action_edges_profile(void)
    __attribute__((alias("twc_start_edges_latch")));
