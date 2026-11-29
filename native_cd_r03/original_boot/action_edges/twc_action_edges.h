#ifndef TWC_ACTION_EDGES_H
#define TWC_ACTION_EDGES_H

/* Report v5 uses the game's packed P1/P2 A/B/C/START mask 0x0f000f00.
 * Keep the shared tail's link names; the producer alias identifies this
 * expanded component without allocating storage. Pending is report + 68.
 * Each button is delivered once at the next original snapshot. Repeated
 * transitions coalesce; order and scene boundaries are not retained.
 */
extern volatile unsigned int twc_pending_start_edges;
void twc_start_edges_latch(void);
void twc_start_edges_consume(void);
void twc_start_edges_tail(void);
void twc_action_edges_profile(void);

#endif
