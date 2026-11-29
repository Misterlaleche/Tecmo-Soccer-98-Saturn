#include "twc_pad.h"

#ifdef TWC_PAD_HOST_TEST
unsigned twc_pad_test_lock(void);
void twc_pad_test_restore(unsigned);
void twc_pad_test_wait(void);
unsigned twc_pad_test_read(unsigned);
void twc_pad_test_write(unsigned, unsigned);
#define LOCK() twc_pad_test_lock()
#define RESTORE(sr) twc_pad_test_restore(sr)
#define WAIT() twc_pad_test_wait()
#define READ(r) twc_pad_test_read(r)
#define WRITE(r,v) twc_pad_test_write(r,v)
#else
void twc_pad_settle(void);
#define LOCK() twc_pad_irq_lock()
#define RESTORE(sr) twc_pad_irq_restore(sr)
#define WAIT() twc_pad_settle()
#define READ(r) (*(volatile unsigned char *)(0x20100000u + (r)))
#define WRITE(r,v) (*(volatile unsigned char *)(0x20100000u + (r)) = (v))
#endif

int twc_pad_hw_sample(unsigned char phases[2][4], unsigned int *sf, unsigned int *sr)
{
    static const unsigned char select[4] = {0x60, 0x20, 0x40, 0};
    unsigned saved_sr = LOCK(), i;
    *sf = READ(0x63); *sr = READ(0x61);
    if (*sf & 1u) {
        RESTORE(saved_sr);
        return 1;
    }
    /* Temporary ownership of both standard-controller ports. The original
     * SGL command queue cannot issue a new command while IRQs are masked.
     * No COMREG, IREG, SF, or physical backup-memory write occurs here.
     */
    WRITE(0x75, 0x60); WRITE(0x77, 0x60);
    WRITE(0x79, 0x60); WRITE(0x7b, 0x60);
    WRITE(0x7f, 0); WRITE(0x7d, 3);
    for (i = 0; i < 4; ++i) {
        WRITE(0x75, select[i]); WRITE(0x77, select[i]);
        WAIT();
        phases[0][i] = (unsigned char)READ(0x75);
        phases[1][i] = (unsigned char)READ(0x77);
    }
    WRITE(0x75, 0x60); WRITE(0x77, 0x60);
    WAIT();
    /* Return to the normal SMPC-controlled pad configuration. This conversion
     * owns digital-pad mode; direct light-gun/analog/custom modes are unsupported.
     */
    WRITE(0x7d, 0); WRITE(0x79, 0); WRITE(0x7b, 0);
    RESTORE(saved_sr);
    return 0;
}
