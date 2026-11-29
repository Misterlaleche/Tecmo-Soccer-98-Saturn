#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "twc_timing_begin.h"
#include "twc_native_backup.h"

volatile unsigned int twc_timing_clock;
volatile unsigned int twc_timing_backup_error;
union { unsigned int alignment; unsigned char bytes[0x300]; } twc_timing_test_window;
static unsigned trapped,trap_command,checks;
void twc_trap_688(unsigned command) { ++trapped; trap_command=command; }
static void eq(unsigned a,unsigned b) { ++checks; assert(a==b); }

int main(void)
{
    static const unsigned commands[]={0,0x10,0x11};
    static const unsigned times[]={0,1,0x1e1e,0x12345678,0xffffffffu};
    static const unsigned unsupported[]={1,0x20,0x21,2,0x12,0xff,0x100,0x80000000u,0xffffffffu};
    unsigned c,t; unsigned char ref[0x300],before[0x300]; TwcNativeBackup b;
    for(c=0;c<sizeof(commands)/sizeof(*commands);++c) for(t=0;t<sizeof(times)/sizeof(*times);++t) {
        memset(ref,0xa5,sizeof(ref)); ref[0x50]=0;
        memset(&b,0,sizeof(b)); b.last_error=0xdeadbeefu;
        memcpy(twc_timing_test_window.bytes,ref,sizeof(ref));
        twc_timing_clock=times[t]; twc_timing_backup_error=0xdeadbeefu; trapped=0;
        eq(twc_backup_timing(&b,ref,commands[c],times[t]),0);
        twc_timing_begin(commands[c]);
        eq(trapped,0);
        eq(memcmp(ref,twc_timing_test_window.bytes,sizeof(ref)),0);
        eq(twc_timing_test_window.bytes[0x53],1);
        eq(b.elapsed_total,0);
        eq(twc_timing_backup_error,b.last_error);
    }
    for(c=0;c<sizeof(unsupported)/sizeof(*unsupported);++c) {
        memset(twc_timing_test_window.bytes,0x5a,sizeof(ref));
        twc_timing_test_window.bytes[0x50]=0;
        memcpy(before,twc_timing_test_window.bytes,sizeof(ref)); trapped=0;
        twc_timing_clock=0xdeadbeefu; twc_timing_backup_error=0xdeadbeefu;
        twc_timing_begin(unsupported[c]);
        eq(trapped,1); eq(trap_command,unsupported[c]);
        eq(memcmp(before,twc_timing_test_window.bytes,sizeof(ref)),0);
        eq(twc_timing_backup_error,0);
    }
    for(c=0;c<sizeof(commands)/sizeof(*commands);++c) for(t=0;t<2;++t) {
        memset(ref,0x5a,sizeof(ref)); ref[0x50]=t ? 255u : 1u;
        memcpy(twc_timing_test_window.bytes,ref,sizeof(ref));
        memcpy(before,ref,sizeof(ref)); trapped=0; twc_timing_backup_error=0;
        eq(twc_backup_timing(&b,ref,commands[c],0x12345678u),-(int)TWC_BACKUP_BAD_SLOT);
        twc_timing_begin(commands[c]);
        eq(trapped,1); eq(trap_command,commands[c]);
        eq(twc_timing_backup_error,b.last_error);
        eq(memcmp(before,twc_timing_test_window.bytes,sizeof(ref)),0);
    }
    printf("{\"passed\":true,\"assertions\":%u,\"supported_cases\":15,\"unsupported_cases\":9,\"invalid_slot_cases\":6}\n",checks);
    return 0;
}
