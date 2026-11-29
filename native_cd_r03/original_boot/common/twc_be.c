#include "twc_be.h"

/* Four byte loads preserve the existing unaligned, explicit-endian contract. */
unsigned twc_read_be32(const volatile unsigned char *w, unsigned p)
{
    return ((unsigned)w[p] << 24) | ((unsigned)w[p + 1] << 16) |
           ((unsigned)w[p + 2] << 8) | w[p + 3];
}
