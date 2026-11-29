#ifndef TWC_START_EDGES_H
#define TWC_START_EDGES_H

/* Home-console input adaptation.  No copyrighted program bytes are included.
 * The linker owns the pending word; the proposed profile aliases it to
 * _twc_kernel_report + 68 until a terminal trap overwrites that report field.
 */
extern volatile unsigned int twc_pending_start_edges;

/* Master VBlank producer, called once after a successful bridge tick has
 * refreshed the native system press record. Pending bits10/20 are P1/P2 START.
 */
void twc_start_edges_latch(void);

/* Tail of the original input snapshot. Replaces only its START bits with the
 * retained physical transitions, then acknowledges under I=15. Suppresses a
 * delayed copy of the same transition through the original SGL shadow path.
 * R0-R7 are caller scratch; R8-R14, PR, GBR and the complete entry SR (including
 * T) are retained. Neither audited caller consumes an R0 return value.
 */
void twc_start_edges_consume(void);
void twc_start_edges_tail(void);

#endif
