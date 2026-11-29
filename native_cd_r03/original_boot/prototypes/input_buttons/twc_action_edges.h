#ifndef TWC_ACTION_EDGES_H
#define TWC_ACTION_EDGES_H

/* Isolated measurement keeps the existing link names so only the authored
 * adapter object is replaced in a non-runnable test link. A promoted profile
 * must explicitly version the changed pending-word representation.
 * Pending uses the game's packed P1/P2 A/B/C/START mask 0x0f000f00.
 */
extern volatile unsigned int twc_pending_start_edges;
void twc_start_edges_latch(void);
void twc_start_edges_consume(void);
void twc_start_edges_tail(void);

#endif
