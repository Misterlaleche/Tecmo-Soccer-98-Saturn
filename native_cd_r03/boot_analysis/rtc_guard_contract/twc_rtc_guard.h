#ifndef TWC_RTC_GUARD_H
#define TWC_RTC_GUARD_H

#define TWC_RTC_COOKIE_ELIGIBLE 0x00010000u
#define TWC_RTC_SECONDS_ADDRESS 0x0605e162u

/* Checked home-console policy for one synchronous CD operation. This component
 * uses no persistent state and does not reschedule the game's coroutines.
 * The caller owns one unchanged cookie on its stack for exactly one begin/end
 * pair. Nested/reentrant operations and reusing a consumed cookie are outside
 * this interface. begin() is strictly read-only and may be used alone in a
 * diagnostic build; omitting end() leaves the original guard untouched.
 *
 * Cookie: bits0..7 = sampled saved R13 low byte; bits8..15 = sampled entry RTC
 * seconds; bit16 = eligible only after all frame/BCD/predicate checks.
 * Bits0..15 remain diagnostic samples when bit16 is clear, and must not be
 * treated as a valid frame or RTC record in that case.
 */
unsigned twc_rtc_guard_begin(void);

/* Call after this same operation completes; result0 means successful native
 * CD completion. Any nonzero result leaves memory unchanged. The exact frame
 * identity and full saved R13 must still match; exit RTC must be valid BCD.
 * Returns1 only when it writes the zero-extended exit seconds to saved R13.
 * Returns0 when ineligible, failed, changed or invalid; it does not normalize
 * invalid data. No RTC byte, other register, task field or clock is modified.
 *
 * This is an explicit new observation boundary after blocking CD loading.
 * It cannot detect every RTC anomaly that happens during the I/O interval.
 * Outside the authorized begin/end pair the original guard remains original.
 */
unsigned twc_rtc_guard_end(unsigned cookie, int read_result);

#ifdef TWC_RTC_GUARD_HOST_TEST
extern volatile unsigned twc_rtc_test_tcb[4];
extern volatile unsigned twc_rtc_test_frame[8];
extern volatile unsigned twc_rtc_test_pointer;
extern volatile unsigned char twc_rtc_test_seconds;
#endif

#endif
