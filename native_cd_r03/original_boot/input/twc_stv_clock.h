#ifndef TWC_STV_CLOCK_H
#define TWC_STV_CLOCK_H

#define TWC_STV_NTSC_CLOCK_INCREMENT 0x55929fadu
#define TWC_STV_CLOCK_FRACTION_OFFSET 0x158u

/* Pure time-update SUBROUTINE for a future full service610 implementation.
 * This is NOT a callable replacement for slot610 and must not be bound there.
 *
 * fraction and counter point to distinct aligned32-bit words owned by caller.
 * On SH2, fraction may be the private mirror of original06000758. Counter is
 * a logical private mirror of the original odd-byte backup counter at20180000;
 * this function never touches arcade or Saturn backup memory.
 *
 * Equivalent arithmetic to JP BIOS ROM0efc plus its ROM0ecc saturation helper:
 * add55929fad to fraction modulo2^32; on positive signed overflow, increment
 * counter by3 with unsigned saturation atffffffff. Returns1 for that overflow
 * event, otherwise0. This return value is an analysis/integration API, not the
 * original firmware's unspecified return-register contract.
 *
 * Does not initialize either value, poll input, award credits, publish state,
 * process reset/test buttons, update checksums or drive cabinet outputs.
 * Caller owns initialization provenance and interrupt/producer synchronization.
 */
unsigned int twc_stv_clock_advance(volatile unsigned int *fraction,
                                    volatile unsigned int *counter);

#endif
