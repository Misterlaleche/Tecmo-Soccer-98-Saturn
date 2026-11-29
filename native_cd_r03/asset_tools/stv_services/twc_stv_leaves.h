#ifndef TWC_STV_LEAVES_H
#define TWC_STV_LEAVES_H

/* The linker owns this 0x300-byte window. It mirrors original addresses
 * 0x06000600..0x060008ff; it is NOT a copy of initialized BIOS state.
 * For the proposed MODE/CD kernel, define _twc_stv_window = 0x06003d00.
 * Leading underscore is the verified SH2 compiler ABI used by this project.
 */
#define TWC_STV_WINDOW_BYTES       0x300u
#define TWC_STV_ORIGINAL_BASE      0x06000600u
#define TWC_STV_SLOT_COPY20        0x060u
#define TWC_STV_SLOT_QUEUE_POP     0x068u
#define TWC_STV_SLOT_COPY4         0x06cu
#define TWC_STV_DATA_0728          0x128u
#define TWC_STV_SNAPSHOT           0x140u
#define TWC_STV_SNAPSHOT_BYTES     20u
#define TWC_STV_EVENT_READ_INDEX   0x15eu
#define TWC_STV_EVENT_WRITE_INDEX  0x15fu
#define TWC_STV_EVENT_DATA         0x170u
#define TWC_STV_EVENT_COUNT        16u
#define TWC_STV_DATA_0798          0x198u
#define TWC_STV_SESSION_FLAGS      0x228u
#define TWC_STV_SESSION_BYTES      4u

extern volatile unsigned char twc_stv_window[TWC_STV_WINDOW_BYTES];

/* Original service 0x660: R4=destination; copies 20 decimal bytes from
 * window+0x140 in ascending byte order. Original R0 is preserved.
 * No destination validation, capacity argument, allocation, or CD operation.
 * R1,R3,R4,R5,R6 and SR.T are caller-clobbered as in the original routine.
 */
void twc_stv_copy20(void *destination);

/* Original service 0x668: no arguments; returns zero if read==write.
 * Otherwise advances read=(read+1)&15 and returns a SIGN-EXTENDED byte from
 * window+0x170+old_read. Valid initialized queue indices are in [0,15].
 * The original has no malformed-state guard; this implementation is exact.
 * No event producer or implicit credit/free-play behavior is installed.
 */
int twc_stv_queue_pop(void);

/* Original service 0x66c: R4=source; copies exactly four bytes to
 * window+0x228 in ascending byte order. Original R0 is preserved.
 * It is a session-state copy, NOT a queue pop and has no defined return value.
 * R1,R3,R4,R5,R6 and SR.T are caller-clobbered as in the original routine.
 */
void twc_stv_copy4(const void *source);

/* All three leaves preserve PR, GBR, R2, R7..R15 and SR bits except T.
 * The only executable change from the verified BIOS leaf paths is the
 * PC-relative state-base load. No firmware byte payload is embedded here.
 * The caller must supply initialized state and exclusive/interrupt-safe
 * access appropriate to its event producer. Bind only these proven slots;
 * unknown services must remain observable traps, not successful no-ops.
 */

#endif
