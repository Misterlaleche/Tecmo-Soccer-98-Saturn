#ifndef TWC_TIMING_BEGIN_H
#define TWC_TIMING_BEGIN_H

/* Link this alias to _twc_native_frame_state + 36. No new clock or BSS. */
extern volatile unsigned int twc_timing_clock;
/* Alias to _twc_native_backup_state + 548, the existing last_error word. */
extern volatile unsigned int twc_timing_backup_error;

/* Original 688 ABI: R4=command. Supports timestamp begin00/10/11 only.
 * Fresh slot0 is required. Invalid slot sets63c1 before trapping; valid slot
 * clears the current backup error. Unsupported commands tail-call trap688.
 * No caller depends on a return value or T. Normal SH C callee saves apply.
 */
void twc_timing_begin(unsigned command);

#endif
