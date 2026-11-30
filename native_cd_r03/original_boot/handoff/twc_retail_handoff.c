#include "twc_smpc.h"
#include "twc_retail_handoff.h"

typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
#define R8(A) (*(volatile u8 *)(A))
#define R16(A) (*(volatile u16 *)(A))
#define R32(A) (*(volatile u32 *)(A))
#ifndef TWC_STV_WINDOW
#define TWC_STV_WINDOW 0x06003d00u
#endif
#define PRIVATE(A) ((TWC_STV_WINDOW | 0x20000000u) + ((A) - 0x600u))
#define WAIT_LIMIT 0x01000000u


static int sound_off(void)
{
    if (!twc_wait_smpc()) return 0;
    R8(0x20100063u) = 1u;
    R8(0x2010001fu) = 7u; /* Saturn SNDOFF, replacing ST-V PDR2 reset wiring. */
    if (!twc_wait_smpc()) return 0;
    return R8(0x2010005fu) == 7u;
}

static void copy_words(u32 destination, u32 source, unsigned count)
{
    volatile u32 *d = (volatile u32 *)destination;
    const volatile u32 *s = (const volatile u32 *)source;
    while (count--) *d++ = *s++;
}

unsigned twc_retail_handoff_reset(void)
{
    unsigned i, j;
    u32 mask;
    void (*set_scu_handler)(u32, u32);
    void (*set_priority_table)(const void *);
    void (*set_scu_mask)(u32);

    __asm__ volatile ("ldc %0,sr" : : "r"(0xf0u) : "memory");
    R8(0xfffffe92u) = 0x10u;
    __asm__ volatile ("nop\n\tnop\n\tnop\n\tnop" : : : "memory");
    /* Both the source tables and the live resident API must be the audited
       retail version. Full BIOS identity is checked by the build/run harness. */
    if (R32(0x20000000u) != 0x20000200u || R32(0x20000004u) != 0x06002000u ||
        R32(0x20000600u) != 0x0600094au || R32(0x20000a00u) != 0x0600094au ||
        R32(0x26000280u) != 0x06000810u || R32(0x26000300u) != 0x06000794u ||
        R32(0x26000340u) != 0x060007b0u) return 0x62801u;

    /* Source BIOS34e6 clears this bit; it does not fabricate a credit/input seed. */
    R32(PRIVATE(0x824u)) &= ~0x40u;
    if (!sound_off()) return 0x62802u;
    R8(PRIVATE(0x65bu)) |= 0x10u;

    /* Keep every interrupt masked while replacing old Jo vectors/callbacks. */
    R32(0x25fe00a0u) = 0xffffffffu;
    R32(0xffffffb0u) &= ~1u; /* DMAOR disable, matching USA ST-V ROM40a8. */
    for (i = 0; i != 3u; ++i) {
        for (j = 0; j != 6u; ++j) R32(0x25fe0000u + i * 32u + j * 4u) = 0u;
        R32(0x25fe0018u + i * 32u) = 7u;
    }
    R32(0x25fe0060u) = 0u;
    R32(0x25fe0080u) = 0u;
    R32(0x25fe00b0u) = 0x1ff01ff0u;
    R32(0x25fe00b4u) = 0x1ff01ff0u;
    R32(0x25fe00b8u) = 0x1fu;
    R32(0x25fe0090u) = 0x3ffu;
    R32(0x25fe0094u) = 0x1ffu;
    R32(0x25fe0098u) = 0u;

    /* Restore only vector pages, not resident code or the new private window.
       These are the retail ROM tables used by its own cold-copy descriptors. */
    copy_words(0x26000000u, 0x20000600u, 128u);
    copy_words(0x26000400u, 0x20000a00u, 128u);
    /* Retail slave boot enables IRQ before entering SGL. Its default stack
      06001000 would push into the resident kernel. Select the original SGL
      stack before that first IRQ, using the verified program literal. */
    R32(0x260002acu) = R32(0x26064e80u);
    __asm__ volatile ("ldc %0,vbr" : : "r"(0x06000000u) : "memory");
    set_scu_handler = (void (*)(u32,u32))R32(0x26000300u);
    for (i = 0x40u; i != 0x60u; ++i) set_scu_handler(i, 0u);
    set_priority_table = (void (*)(const void *))R32(0x26000280u);
    set_priority_table((const void *)0x20001080u);

    /* SH2 defaults written by USA ST-V ROM3020(R4=1), before SGL init. */
    R16(0xfffffee0u) = 1u;
    R16(0xfffffee2u) = 0u;
    R16(0xfffffe60u) = 0x0100u;
    R16(0xfffffe62u) = 0x6061u;
    R16(0xfffffe64u) = 0x6263u;
    R16(0xfffffe66u) = 0x6465u;
    R16(0xfffffe68u) = 0x6600u;
    R16(0xfffffee4u) = 0x6869u;
    R32(0xffffffa8u) = 0x6cu;
    R32(0xffffffa0u) = 0x6du;
    R32(0xffffff0cu) = 0x6eu;
    R8(0xfffffe10u) = 0x81u;

    /* CPU implementation differs from ST-V's manual tag clear, but CCR purge
       and final enable have the same required cache postcondition. */
    R8(0xfffffe92u) = 0x10u;
    __asm__ volatile ("nop\n\tnop\n\tnop\n\tnop" : : : "memory");
    R8(0xfffffe92u) = 1u;

    /* Equivalent to oldmask & -2 | 0x7ffe. Retail wrappers restore this shadow. */
    mask = (R32(0x26000348u) & 0xfffffffeu) | 0x7ffeu;
    set_scu_mask = (void (*)(u32))R32(0x26000340u);
    set_scu_mask(mask);

#if !TWC_CONSOLE_MODE
    {
        unsigned result=twc_retail_handoff_display_off();
        if (result) return result;
    }
#endif
    __asm__ volatile ("ldc %0,gbr\n\tldc %1,sr"
                      : : "r"(0xfffffe00u), "r"(0u) : "memory");
    return 0u;
}
