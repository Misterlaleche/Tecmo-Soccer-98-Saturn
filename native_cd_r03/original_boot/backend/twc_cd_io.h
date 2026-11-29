#ifndef TWC_CD_IO_H
#define TWC_CD_IO_H
#include "twc_cd_internal.h"

/* Host tests model register transactions, not optical/ODE hardware timing. */
#ifdef TWC_CD_HW_HOST_TEST
twc_cd_u16 twc_cd_test_read16(twc_cd_u32 address);
void twc_cd_test_write16(twc_cd_u32 address, twc_cd_u16 value);
twc_cd_u32 twc_cd_test_read32(twc_cd_u32 address);
twc_cd_u32 twc_cd_test_irq_lock(void);
void twc_cd_test_irq_restore(twc_cd_u32 sr);
#define R16(a) twc_cd_test_read16(a)
#define W16(a,v) twc_cd_test_write16((a),(twc_cd_u16)(v))
#define R32(a) twc_cd_test_read32(a)
#define IRQ_LOCK() twc_cd_test_irq_lock()
#define IRQ_RESTORE(sr) twc_cd_test_irq_restore(sr)
#define WAIT_LIMIT 256u
#else
#define R16(a) (*(volatile twc_cd_u16 *)(a))
#define W16(a,v) (*(volatile twc_cd_u16 *)(a) = (twc_cd_u16)(v))
#define R32(a) (*(volatile twc_cd_u32 *)(a))
static inline twc_cd_u32 cd_irq_lock(void)
{
    twc_cd_u32 sr, locked;
    __asm__ volatile ("stc sr,%0" : "=r"(sr));
    locked = sr | 0xf0u;
    __asm__ volatile ("ldc %0,sr" : : "r"(locked) : "memory", "t");
    return sr;
}
static inline void cd_irq_restore(twc_cd_u32 sr)
{
    __asm__ volatile ("ldc %0,sr" : : "r"(sr) : "memory", "t");
}
#define IRQ_LOCK() cd_irq_lock()
#define IRQ_RESTORE(sr) cd_irq_restore(sr)
#define WAIT_LIMIT 12000000u
#endif
#endif
