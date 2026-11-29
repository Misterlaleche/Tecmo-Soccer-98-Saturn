#include "twc_rtc_guard.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

volatile unsigned twc_rtc_test_tcb[4];
volatile unsigned twc_rtc_test_frame[8];
volatile unsigned twc_rtc_test_pointer;
volatile unsigned char twc_rtc_test_seconds;

static unsigned assertions, cases;
#define CHECK(x) do { ++assertions; if (!(x)) { \
 fprintf(stderr,"FAIL line%d: %s\n",__LINE__,#x); exit(1); } } while (0)

typedef struct Snapshot {
    unsigned tcb[4], frame[8], pointer;
    unsigned char seconds;
} Snapshot;

static void snapshot(Snapshot *s)
{
    unsigned i;
    memset(s,0,sizeof(*s));
    for(i=0;i<4;++i) s->tcb[i]=twc_rtc_test_tcb[i];
    for(i=0;i<8;++i) s->frame[i]=twc_rtc_test_frame[i];
    s->pointer=twc_rtc_test_pointer; s->seconds=twc_rtc_test_seconds;
}

static void fixture(unsigned previous, unsigned current)
{
    unsigned i;
    twc_rtc_test_tcb[0]=0x00800003u;
    twc_rtc_test_tcb[1]=0x060c4be0u;
    twc_rtc_test_tcb[2]=0x06036b78u;
    twc_rtc_test_tcb[3]=0x060c4800u;
    for(i=0;i<8;++i) twc_rtc_test_frame[i]=0x12340000u+i;
    twc_rtc_test_frame[0]=0x06036b9au;
    twc_rtc_test_frame[1]=0x0607651cu;
    twc_rtc_test_frame[2]=previous;
    twc_rtc_test_pointer=0x0605e15cu;
    twc_rtc_test_seconds=(unsigned char)current;
}

static unsigned begin_read_only(void)
{
    Snapshot before,after; unsigned cookie;
    snapshot(&before); cookie=twc_rtc_guard_begin(); snapshot(&after);
    CHECK(!memcmp(&before,&after,sizeof(before)));
    CHECK((cookie & 255u)==(before.frame[2] & 255u));
    CHECK(((cookie >> 8) & 255u)==before.seconds);
    CHECK(!(cookie & ~0x1ffffu));
    return cookie;
}

static void end_checked(unsigned cookie, int io_result, int expect_write)
{
    Snapshot before,after; unsigned result;
    snapshot(&before); result=twc_rtc_guard_end(cookie,io_result); snapshot(&after);
    CHECK(result==(unsigned)expect_write);
    if(expect_write) before.frame[2]=before.seconds;
    CHECK(!memcmp(&before,&after,sizeof(before)));
}

static void predicate_cases(void)
{
    static const struct {unsigned old,current,eligible;} tests[]={
        {0x31,0x31,1}, /* unchanged -> original retry */
        {0x31,0x39,1}, {0x39,0x31,1}, /* original permits both within decade */
        {0x31,0x40,1}, {0x39,0x49,1}, {0x00,0x19,1},
        {0x48,0x51,1}, /* actual intact run05 */
        {0x59,0x00,1}, {0x59,0x09,1}, {0x09,0x00,1},
        {0x31,0x54,0}, /* actual run07 pending rejection */
        {0x45,0x22,0}, /* actual run08 pre-wipe trace */
        {0x00,0x20,0}, {0x58,0x11,0}, {0x50,0x10,0},
        {0x10,0x09,0}, {0x00,0x59,0},
        {0x1a,0x1b,0}, {0x59,0x0a,0}, {0x60,0x00,0},
        {0x7f,0x80,0}, {0x80,0x80,0}, {0xff,0xff,0},
        {0xffffff31u,0x31,0}, {0x80000000u,0x00,0}
    };
    unsigned i,cookie;
    for(i=0;i<sizeof(tests)/sizeof(tests[0]);++i) {
        ++cases; fixture(tests[i].old,tests[i].current);cookie=begin_read_only();
        CHECK(!!(cookie&TWC_RTC_COOKIE_ELIGIBLE)==tests[i].eligible);
        /* An ineligible entry may not gain forgiveness on a later valid exit. */
        if(!tests[i].eligible) {
            twc_rtc_test_seconds=0x05;end_checked(cookie,0,0);
        }
    }
}

static void io_boundaries(void)
{
    unsigned cookie;
    ++cases;fixture(0x31,0x33);cookie=begin_read_only();
    twc_rtc_test_seconds=0x54;end_checked(cookie,0,1); /* long known I/O gap */
    ++cases;fixture(0x48,0x51);cookie=begin_read_only();
    twc_rtc_test_seconds=0x22;end_checked(cookie,0,1); /* minute wrap */
    ++cases;fixture(0x00,0x00);cookie=begin_read_only();
    CHECK(cookie&TWC_RTC_COOKIE_ELIGIBLE);end_checked(cookie,0,1); /* old0 valid */
    ++cases;fixture(0x31,0x33);cookie=begin_read_only();
    twc_rtc_test_seconds=0x54;end_checked(cookie,-1,0);end_checked(cookie,7,0);
    ++cases;fixture(0x31,0x33);cookie=begin_read_only();
    twc_rtc_test_seconds=0x54;end_checked(cookie&~TWC_RTC_COOKIE_ELIGIBLE,0,0);
    ++cases;fixture(0x31,0x33);cookie=begin_read_only();
    twc_rtc_test_seconds=0x6a;end_checked(cookie,0,0);
    ++cases;fixture(0x31,0x33);cookie=begin_read_only();
    twc_rtc_test_frame[2]=0x32;twc_rtc_test_seconds=0x54;end_checked(cookie,0,0);
    ++cases;fixture(0x31,0x33);cookie=begin_read_only();
    twc_rtc_test_seconds=0x54;end_checked(cookie,0,1);
    /* A new checked transaction may cross a minute too. */
    cookie=begin_read_only();twc_rtc_test_seconds=0x08;end_checked(cookie,0,1);
    ++cases;twc_rtc_test_seconds=0x31;cookie=begin_read_only();
    CHECK(!(cookie&TWC_RTC_COOKIE_ELIGIBLE));
    twc_rtc_test_seconds=0x32;end_checked(cookie,0,0); /* later outside-I/O fault */
    /* Common clock translation does not preserve the source tens predicate:
       old00/entry19 is allowed, delta1 gives old01/exit20, which is rejected. */
    ++cases;fixture(0x00,0x19);cookie=begin_read_only();
    CHECK(cookie&TWC_RTC_COOKIE_ELIGIBLE);
    twc_rtc_test_seconds=0x20;end_checked(cookie,0,1);
    fixture(0x01,0x20);CHECK(!(begin_read_only()&TWC_RTC_COOKIE_ELIGIBLE));
    /* Without end(), even an armed diagnostic entry performs no mutation. */
    ++cases;fixture(0x31,0x33);(void)begin_read_only();
    twc_rtc_test_seconds=0x54;CHECK(twc_rtc_test_frame[2]==0x31);
}

static void identity_changes(void)
{
    unsigned i,cookie;
    volatile unsigned *targets[]={
        &twc_rtc_test_tcb[0],&twc_rtc_test_tcb[1],&twc_rtc_test_tcb[2],
        &twc_rtc_test_tcb[3],&twc_rtc_test_frame[0],&twc_rtc_test_frame[1],
        &twc_rtc_test_pointer
    };
    for(i=0;i<sizeof(targets)/sizeof(targets[0]);++i) {
        ++cases;fixture(0x31,0x33);
        if(i==0) *targets[i]^=0x10000u;else *targets[i]+=4u;
        cookie=begin_read_only();CHECK(!(cookie&TWC_RTC_COOKIE_ELIGIBLE));
        twc_rtc_test_seconds=0x54;end_checked(cookie,0,0);
        ++cases;fixture(0x31,0x33);cookie=begin_read_only();
        if(i==0) *targets[i]^=0x10000u;else *targets[i]+=4u;
        twc_rtc_test_seconds=0x54;end_checked(cookie,0,0);
    }
    /* Countdown changes do not alter the identity of the suspended frame. */
    ++cases;fixture(0x31,0x33);cookie=begin_read_only();
    twc_rtc_test_tcb[0]=0x00800000u;twc_rtc_test_seconds=0x54;end_checked(cookie,0,1);
    /* R9 can point to the approved trace stub; it is not frame identity. */
    ++cases;fixture(0x31,0x33);twc_rtc_test_frame[6]=0x06002114u;
    cookie=begin_read_only();CHECK(cookie&TWC_RTC_COOKIE_ELIGIBLE);
    twc_rtc_test_seconds=0x54;end_checked(cookie,0,1);
}

static void invalid_exit_bytes(void)
{
    unsigned byte,cookie,invalid=0;
    /* This explicit decimal-to-BCD set is independent of the production test. */
    unsigned char valid[256]={0};
    for(byte=0;byte<60;++byte) valid[(byte/10)*16+byte%10]=1;
    for(byte=0;byte<256;++byte) if(!valid[byte]) {
        ++invalid;fixture(0x31,0x33);cookie=begin_read_only();
        twc_rtc_test_seconds=(unsigned char)byte;end_checked(cookie,0,0);
    }
    CHECK(invalid==196u);
}

int main(void)
{
    predicate_cases();io_boundaries();identity_changes();invalid_exit_bytes();
    printf("{\"passed\":true,\"named_cases\":%u,\"invalid_exit_bytes\":196,\"assertions\":%u}\n",
           cases,assertions);
    return 0;
}
