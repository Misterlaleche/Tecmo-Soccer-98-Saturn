#include "twc_rtc_guard.h"

#ifdef TWC_RTC_GUARD_HOST_TEST
#define TCB twc_rtc_test_tcb
#define FRAME twc_rtc_test_frame
#define RTC_POINTER twc_rtc_test_pointer
#define RTC_SECONDS twc_rtc_test_seconds
#else
#define TCB ((const volatile unsigned *)0x06078108u)
#define FRAME ((volatile unsigned *)0x060c4be0u)
#define RTC_POINTER (*(const volatile unsigned *)0x0607651cu)
#define RTC_SECONDS (*(const volatile unsigned char *)TWC_RTC_SECONDS_ADDRESS)
#endif

static int frame_matches(void)
{
    /* All accesses use fixed, audited addresses. An untrusted saved SP or RTC
     * pointer is compared to its expected value and is never dereferenced. */
    return (TCB[0] >> 16) == 0x0080u && TCB[1] == 0x060c4be0u
        && TCB[2] == 0x06036b78u && TCB[3] == 0x060c4800u
        && FRAME[0] == 0x06036b9au && FRAME[1] == 0x0607651cu
        && RTC_POINTER == 0x0605e15cu;
}

static int valid_bcd(unsigned value)
{
    /* Check the complete saved word too; do not normalize corrupt high bits. */
    return value <= 0x59u && (value & 15u) <= 9u;
}

unsigned twc_rtc_guard_begin(void)
{
    const unsigned previous = FRAME[2], current = RTC_SECONDS;
    unsigned cookie = (previous & 255u) | (current << 8);
    unsigned old_tens, current_tens, next;
    if (!frame_matches() || !valid_bcd(previous) || !valid_bcd(current))
        return cookie;
    /* For valid BCD, these are exactly the original non-rejecting cases,
     * including its unchanged-byte retry and same-decade backward changes. */
    old_tens = previous & 0xf0u; current_tens = current & 0xf0u;
    next = old_tens == 0x50u ? 0u : old_tens + 0x10u;
    if (current_tens == old_tens || current_tens == next)
        cookie |= TWC_RTC_COOKIE_ELIGIBLE;
    return cookie;
}

unsigned twc_rtc_guard_end(unsigned cookie, int read_result)
{
    unsigned current;
    if (read_result || !(cookie & TWC_RTC_COOKIE_ELIGIBLE)
        || !frame_matches() || FRAME[2] != (cookie & 255u))
        return 0;
    current = RTC_SECONDS;
    if (!valid_bcd(current)) return 0;
    FRAME[2] = current;
    return 1;
}
