#ifndef TWC_STV_CONFIG_H
#define TWC_STV_CONFIG_H

#include "twc_stv_leaves.h"

#define TWC_STV_SLOT_COPY8 0x034u
#define TWC_STV_GAME_INDEX 0x050u

/* Optional original service 0x634. R4=destination. Copies 8 bytes in ascending
 * order from window+0x19e+sign_extend8(10*B(window+0x50)). No profile is seeded.
 * Preserves original R0, PR, GBR, MACL, R7..R15; clobbers R1..R6 and SR.T.
 * The source index is deliberately truncated/sign-extended exactly as in the
 * firmware. All 256 byte-valued indices fit within the 0x300-byte window, but
 * that fact does not establish the semantic validity of a profile.
 */
void twc_stv_copy8(void *destination);

#endif
