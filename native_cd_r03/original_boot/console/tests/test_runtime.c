/* Native renderer with only MMIO and original call boundaries substituted. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stddef.h>
#include "../twc_console.h"
#include "../console_runtime.h"
#include "../../kernel.h"
#include "../../backend/twc_cd.h"

static unsigned char ram[0x100000], vram[0x80000], hardware[0x200], scratch[0x800];
static unsigned char before_vram[0x80000];
static unsigned join_calls, crt_calls, boundary_error;
static unsigned mode_calls, original_mode, view_calls, view_args[5], original_scope;
static unsigned tick_in_original;
/* Existing native cache lines do not observe an uncached-alias write.
 * Only these mutable original literals/style need a separate model view. */
static unsigned uncached_literals[3];
static unsigned short uncached_style;
volatile TwcKernelReport twc_kernel_report;
TwcCdReport twc_cd_status;

static void *regptr(unsigned a)
{
    if(a>=0x26008e78u && a<0x26008e84u) return (unsigned char *)uncached_literals+a-0x26008e78u;
    if(a==0x26096240u) return &uncached_style;
    a &= ~0x20000000u;
    if (a >= 0x06000000u && a < 0x06100000u) return ram+a-0x06000000u;
    if (a >= 0x05e00000u && a < 0x05e80000u) return vram+a-0x05e00000u;
    if (a >= 0x05f80000u && a < 0x05f80200u) return hardware+a-0x05f80000u;
    if (a >= 0x002ff000u && a < 0x002ff800u) return scratch+a-0x002ff000u;
    fprintf(stderr,"unexpected address %08x\n",a); abort();
}
#undef TWC_CONSOLE_STATE
#define TWC_CONSOLE_STATE ((volatile TwcConsoleState *)regptr(0x06009480u))
#define TWC_CONSOLE_R8(a) (*(volatile TwcConsoleU8 *)regptr(a))
#define TWC_CONSOLE_R16(a) (*(volatile TwcConsoleU16 *)regptr(a))
#define TWC_CONSOLE_R32(a) (*(volatile TwcConsoleU32 *)regptr(a))

static unsigned join_original(void)
{
    unsigned i;
    ++join_calls;
    for (i=0;i<3;++i)
        if (TWC_CONSOLE_R32(0x06008e78u+4*i) != 0x06064908u) boundary_error=1;
    if (TWC_CONSOLE_R16(0x06096240u)!=0x7000u) boundary_error=2;
    return 0x12345678u;
}
static void mode_original(unsigned mode)
{
    ++mode_calls; original_mode=mode;
    original_scope=twc_console_runtime_state.loading_scope;
    if(tick_in_original) twc_console_runtime_tick();
}
static void view_original(unsigned x,unsigned width,unsigned y,unsigned height,unsigned frames)
{
    ++view_calls;
    view_args[0]=x; view_args[1]=width; view_args[2]=y;
    view_args[3]=height; view_args[4]=frames;
    original_scope=twc_console_runtime_state.loading_scope;
    if(tick_in_original) twc_console_runtime_tick();
}
static void (*epr_function(unsigned a))(void)
{
    if (a==0x06008ba0u) return (void (*)(void))join_original;
    if (a==0x0603c7e0u) return (void (*)(void))mode_original;
    if (a==0x0600a19cu) return (void (*)(void))view_original;
    fprintf(stderr,"unexpected original call %08x\n",a); abort();
}
#define TWC_CONSOLE_EPR(type,a) ((type)epr_function(a))
void twc_console_crt_apply(void) { ++crt_calls; }

#ifndef TWC_RUNTIME_SOURCE
#define TWC_RUNTIME_SOURCE "../console_runtime.c"
#endif
#include TWC_RUNTIME_SOURCE

static unsigned short *model_cell(unsigned x,unsigned y)
{ return (unsigned short *)(vram+0x7c000u+128u*y+2u*(x&63u)+(x>=64u?0x2000u:0)); }

static void setup(void)
{
    unsigned i;
    memset(ram,0,sizeof(ram)); memset(vram,0x5a,sizeof(vram));
    memset(hardware,0,sizeof(hardware)); memset(scratch,0xa5,sizeof(scratch));
    memset((void *)&twc_kernel_report,0,sizeof(twc_kernel_report));
    memset(&twc_cd_status,0,sizeof(twc_cd_status));
    memset((void *)&twc_console_runtime_state,0,sizeof(twc_console_runtime_state));
    join_calls=crt_calls=boundary_error=0;
    mode_calls=original_mode=view_calls=original_scope=tick_in_original=0;
    memset(view_args,0,sizeof(view_args));
    TWC_CONSOLE_STATE->magic=TWC_CONSOLE_MAGIC;
    TWC_CONSOLE_R16(0x25f80004u)=8u;
    TWC_CONSOLE_R16(0x260ffcc0u)=0x8103u;
    TWC_CONSOLE_R16(0x260ffdd0u)=0x53u;
    for(i=0;i<3;++i) TWC_CONSOLE_R16(0x260ffdd4u+2*i)=0x100u;
    /* Repeated synthetic descriptors distinguish top/bottom and width. */
    for(i=32;i<128;++i) {
        unsigned a=0x06070ad4u+(i-32u)*8u;
        /* All letters used by our labels are two cells except I; spaces
         * and progress glyphs are one. The source contract checks EPR. */
        unsigned narrow=i=='I' || i==' ' || i=='.' || i=='|';
        TWC_CONSOLE_R16(a)=(unsigned short)((narrow?0x8000u:0u)|i);
        TWC_CONSOLE_R16(a+2)=(unsigned short)(0x200u+i);
        TWC_CONSOLE_R16(a+4)=(unsigned short)(0x100u+i);
        TWC_CONSOLE_R16(a+6)=(unsigned short)(0x300u+i);
    }
    twc_kernel_report.phase=TWC_KERNEL_READING;
    twc_kernel_report.log_sequence=2;
    twc_cd_status.bytes_copied=1000;
    twc_cd_status.requested_bytes=32768;
    twc_console_loading_begin();
}

static void setup_match(void)
{
    setup();
    TWC_CONSOLE_R8(0x060792a5u)=5;
    TWC_CONSOLE_R16(0x06097148u)=3;
    twc_console_loading_mode(0);
}

static void setup_boot(void)
{
    setup(); twc_kernel_report.log_sequence=1;
    twc_kernel_report.phase=TWC_KERNEL_READ_DONE;
    twc_cd_status.bytes_copied=90000;
    twc_console_loading_begin();
}

#define CHECK(C) do { if(!(C)) { fprintf(stderr,"line%d: %s\n",__LINE__,#C); return 1; } } while(0)

static int state_layout(void)
{
    CHECK(sizeof(TwcConsoleRuntimeState)==32);
    CHECK(offsetof(TwcConsoleRuntimeState,start_bytes)==16);
    CHECK(offsetof(TwcConsoleRuntimeState,loading_scope)==20);
    CHECK(offsetof(TwcConsoleRuntimeState,done)==24);
    CHECK(offsetof(TwcConsoleRuntimeState,total)==28);
    return 0;
}

static int progress(void)
{
    setup_match(); twc_console_runtime_tick();
    CHECK(twc_console_runtime_state.active && twc_console_runtime_state.done==0);
    CHECK(*model_cell(92,13)=='.'*2u);
    twc_cd_status.bytes_copied+=16384; twc_console_runtime_tick();
    CHECK(twc_console_runtime_state.done==16384 && twc_console_runtime_state.total==32768);
    CHECK(*model_cell(107,13)=='|'*2u && *model_cell(108,13)=='.'*2u);
    twc_cd_status.bytes_copied+=50000; twc_console_runtime_tick();
    CHECK(twc_console_runtime_state.done==32768 && *model_cell(123,13)=='|'*2u);
    CHECK(twc_console_runtime_state.shows==1 && twc_console_runtime_state.ticks==3);
    return 0;
}
static int hidden_ownership(void)
{
    unsigned x,y;
    setup_match(); memcpy(before_vram,vram,sizeof(vram)); twc_console_runtime_tick();
    CHECK(twc_console_runtime_state.active && memcmp(vram,before_vram,sizeof(vram)));
    for(y=0;y<64;++y) for(x=0;x<128;++x)
        if(x<92 || x>123 || y<10 || y>17) CHECK(*model_cell(x,y)==0x5a5a);
    /* A native whole-map clear while loading must survive the handoff. */
    memset(vram+0x7c000,0,0x4000);
    TWC_CONSOLE_R16(0x260ffdd4u)=0;
    twc_console_runtime_tick();
    CHECK(!twc_console_runtime_state.active);
    for(x=0x7c000;x<0x80000;++x) CHECK(vram[x]==0);
    CHECK(!memcmp(vram,before_vram,0x7c000));
    return 0;
}
static int shadow_restore(void)
{
    setup_match(); twc_console_runtime_tick();
    TWC_CONSOLE_R16(0x260ffdd4u)=0;
    TWC_CONSOLE_R16(0x260ffce0u)=0x12u;
    TWC_CONSOLE_R16(0x260ffd90u)=0x8765u;
    TWC_CONSOLE_R16(0x260ffddau)=0x66u;
    twc_console_runtime_tick();
    CHECK(TWC_CONSOLE_R16(0x25f80020u)==0x12u);
    CHECK(TWC_CONSOLE_R16(0x25f800d0u)==0x8765u);
    CHECK(TWC_CONSOLE_R16(0x25f8011au)==0x66u);
    CHECK(crt_calls==1u);
    return 0;
}
static int early_capa(void)
{
    setup_boot();
    twc_console_runtime_tick();
    CHECK(twc_console_runtime_state.active && twc_console_runtime_state.done==0);
    twc_cd_status.bytes_copied+=32768; twc_console_runtime_tick();
    CHECK(twc_console_runtime_state.done==32768);
    TWC_CONSOLE_R8(0x260764fcu)=1;
    TWC_CONSOLE_R32(0x06078040u)=0x06005270u;
    TWC_CONSOLE_R16(0x260ffdd4u)=0; twc_console_runtime_tick();
    TWC_CONSOLE_R16(0x260ffdd4u)=0x100; twc_console_runtime_tick();
    CHECK(!twc_console_runtime_state.active && twc_console_runtime_state.shows==1);
    return 0;
}
static int first_sgl_vblank(void)
{
    unsigned i;
    /* SGL has completed VRAM/font initialization and enabled interrupts,
     * but still holds its initial synchronization counter at five. */
    setup_boot();
    TWC_CONSOLE_R8(0x260ffc13u)=5;
    TWC_CONSOLE_R16(0x260ffdd0u)=0;
    for(i=0;i<3;++i) TWC_CONSOLE_R16(0x260ffdd4u+i*2u)=0;
    TWC_CONSOLE_R8(0x260ffc1bu)=1;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    TWC_CONSOLE_R8(0x260ffc1bu)=0; TWC_CONSOLE_R16(0x25f80004u)=0;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    TWC_CONSOLE_R16(0x25f80004u)=8;
    TWC_CONSOLE_R8(0x260764fcu)=1;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    TWC_CONSOLE_R8(0x260764fcu)=0; TWC_CONSOLE_STATE->screen=TWC_CONSOLE_OPTIONS;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    TWC_CONSOLE_STATE->screen=TWC_CONSOLE_GAME; twc_console_runtime_state.paused=1;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    twc_console_runtime_state.paused=0; twc_kernel_report.phase=TWC_KERNEL_TRAPPED;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    twc_kernel_report.phase=TWC_KERNEL_READ_DONE;
    twc_console_runtime_tick();
    CHECK(twc_console_runtime_state.active && twc_console_runtime_state.shows==1);
    CHECK(twc_console_runtime_state.done==0 && twc_console_runtime_state.start_bytes==90000);
    CHECK(*model_cell(105,10)=='L'*2u && *model_cell(92,13)=='.'*2u);
    CHECK(TWC_CONSOLE_R16(0x25f80028u)==0x10u);
    CHECK(TWC_CONSOLE_R8(0x260ffc13u)==5 && TWC_CONSOLE_R8(0x260ffc1bu)==0);
    /* Direct CAPA I/O uses the same byte baseline; no elapsed-frame fill. */
    twc_console_runtime_tick(); CHECK(twc_console_runtime_state.done==0);
    twc_cd_status.bytes_copied+=16384; twc_console_runtime_tick();
    CHECK(twc_console_runtime_state.done==16384);
    TWC_CONSOLE_R8(0x260ffc13u)=0; TWC_CONSOLE_R8(0x260764fcu)=1;
    TWC_CONSOLE_R32(0x06078040u)=0x06005270u;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    CHECK(twc_console_runtime_state.loading_scope==TWC_LOADING_NONE);
    return 0;
}
static int title_return(void)
{
    setup(); TWC_CONSOLE_R16(0x260ffdd4u)=0;
    twc_kernel_report.last_caller=0x060051f8u;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    TWC_CONSOLE_R16(0x260ffdd4u)=0x100;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    twc_kernel_report.phase=TWC_KERNEL_READ_DONE;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    twc_console_runtime_tick(); CHECK(twc_console_runtime_state.shows==0);
    return 0;
}
static int scope_exclusions(void)
{
    unsigned scene,phase,caller,mode;
    const unsigned callers[]={0u,0x060051f8u,0x0600870cu};
    /* A black screen or an old completed caller does not identify a load
     * belonging to boot or a confirmed match. Exercise the real renderer,
     * including stale VIEW selection and retired match task metadata. */
    for(scene=0;scene<=5;++scene) for(phase=TWC_KERNEL_READING;
        phase<=TWC_KERNEL_READ_DONE;++phase) for(caller=0;caller<3;++caller)
        for(mode=0;mode<2;++mode) {
            setup();
            TWC_CONSOLE_R8(0x060792a5u)=(unsigned char)scene;
            TWC_CONSOLE_R8(0x060764fcu)=(unsigned char)mode;
            TWC_CONSOLE_R8(0x06079308u)=0x34;
            TWC_CONSOLE_R16(0x06097148u)=3;
            TWC_CONSOLE_R32(0x06078060u)=0x0600d114u;
            twc_kernel_report.phase=phase;
            twc_kernel_report.last_caller=callers[caller];
            memcpy(before_vram,vram,sizeof(vram));
            twc_console_runtime_tick();
            CHECK(!twc_console_runtime_state.active);
            CHECK(twc_console_runtime_state.shows==0);
            CHECK(!memcmp(before_vram,vram,sizeof(vram)));
        }
    return 0;
}
static int mode_scope_boundaries(void)
{
    unsigned scene,players,choice,mode;
    /* These modes are reached at specific original call sites. A retained
     * VIEW choice is insufficient until mode0 is entered at that boundary. */
    for(scene=0;scene<=5;++scene) for(players=0;players<=3;++players)
        for(choice=0;choice<2;++choice) for(mode=0;mode<=2;++mode) {
            unsigned expected=scene==5u && !mode && (players==3u || choice);
            setup();
            TWC_CONSOLE_R8(0x060792a5u)=(unsigned char)scene;
            TWC_CONSOLE_R16(0x06097148u)=(unsigned short)players;
            TWC_CONSOLE_R8(0x06079308u)=(unsigned char)(choice?0x34:0);
            /* Begin with stale permission, as at a cancelled VIEW fade. */
            twc_console_runtime_state.loading_scope=TWC_LOADING_MATCH;
            tick_in_original=1;
            twc_console_loading_mode(mode);
            CHECK(mode_calls==1 && original_mode==mode);
            CHECK(original_scope==(expected?TWC_LOADING_MATCH:TWC_LOADING_NONE));
            CHECK(twc_console_runtime_state.active==expected);
            CHECK(twc_console_runtime_state.shows==expected);
        }
    return 0;
}
static int selector_and_interactive_view(void)
{
    unsigned task,players;
    const unsigned entries[]={0x060085e6u,0x060086f4u};
    for(task=0;task<2;++task) for(players=1;players<=3;++players) {
        setup(); TWC_CONSOLE_R8(0x060792a5u)=5;
        TWC_CONSOLE_R16(0x06097148u)=(unsigned short)players;
        TWC_CONSOLE_R8(0x06079308u)=0x34;
        TWC_CONSOLE_R16(0x06078058u)=1;
        TWC_CONSOLE_R32(0x06078060u)=entries[task];
        twc_console_loading_mode(task+1u);
        twc_kernel_report.last_caller=0x0600870cu;
        twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
        twc_kernel_report.phase=TWC_KERNEL_READ_DONE;
        twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
        /* Hover file reads preserve the exclusion, even with a retained
         * camera value and either/both selected players. */
        twc_kernel_report.phase=TWC_KERNEL_READING;
        ++twc_kernel_report.log_sequence; twc_console_loading_begin();
        twc_cd_status.bytes_copied+=1024;
        twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
        CHECK(!twc_console_runtime_state.shows && !twc_console_runtime_state.loading_scope);
    }
    return 0;
}
static int interrupted_view_restart(void)
{
    unsigned pending;
    for(pending=0;pending<2;++pending) {
        setup(); TWC_CONSOLE_R8(0x060792a5u)=5;
        TWC_CONSOLE_R16(0x06097148u)=1;
        TWC_CONSOLE_R8(0x06079308u)=0x34;
        TWC_CONSOLE_R16(0x260ffdd4u)=(unsigned short)(pending?0:0x100);
        twc_console_loading_view(0,704,0,448,16);
        twc_console_runtime_tick();
        CHECK(twc_console_runtime_state.loading_scope==TWC_LOADING_MATCH);
        CHECK(twc_console_runtime_state.active==!pending);
        /* P2 joins before the VIEW child retires. Original control returns
         * to8400: mode1 must cancel before its first selector I/O/VBlank. */
        TWC_CONSOLE_R16(0x06097148u)=3;
        TWC_CONSOLE_R16(0x260ffdd4u)=0x100;
        tick_in_original=1; twc_console_loading_mode(1);
        CHECK(original_scope==TWC_LOADING_NONE && original_mode==1);
        CHECK(!twc_console_runtime_state.active && !twc_console_runtime_state.loading_scope);
        ++twc_kernel_report.log_sequence; twc_console_loading_begin();
        twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
        CHECK(twc_console_runtime_state.shows==!pending);
    }
    return 0;
}
static int boot_closes_before_logo(void)
{
    setup_boot(); twc_console_runtime_tick();
    CHECK(twc_console_runtime_state.active && twc_console_runtime_state.loading_scope==TWC_LOADING_BOOT);
    /* Later real startup reads retain BOOT but use normal native-font
     * readiness. The last one is TECMO.DAT, before creating logo task0. */
    TWC_CONSOLE_R8(0x060764fcu)=1;
    twc_kernel_report.phase=TWC_KERNEL_READING;
    twc_kernel_report.log_sequence=9; twc_console_loading_begin();
    twc_cd_status.bytes_copied+=8192; twc_console_runtime_tick();
    CHECK(twc_console_runtime_state.active && twc_console_runtime_state.done==8192);
    TWC_CONSOLE_R32(0x06078040u)=0x06005270u;
    twc_console_runtime_tick();
    CHECK(!twc_console_runtime_state.active && !twc_console_runtime_state.loading_scope);
    CHECK(crt_calls==1);
    TWC_CONSOLE_R32(0x06078040u)=0;
    twc_kernel_report.phase=TWC_KERNEL_READING;
    twc_kernel_report.log_sequence=10; twc_console_loading_begin();
    twc_console_runtime_tick();
    CHECK(!twc_console_runtime_state.active && twc_console_runtime_state.shows==1);
    return 0;
}
static int match_scope_closes(void)
{
    unsigned cause;
    for(cause=0;cause<2;++cause) {
        setup_match(); twc_console_runtime_tick();
        CHECK(twc_console_runtime_state.active);
        if(cause) TWC_CONSOLE_R8(0x060792a5u)=1;
        else TWC_CONSOLE_R16(0x260ffdd4u)=0x101;
        twc_console_runtime_tick();
        CHECK(!twc_console_runtime_state.active && !twc_console_runtime_state.loading_scope);
        TWC_CONSOLE_R8(0x060792a5u)=5;
        TWC_CONSOLE_R16(0x260ffdd4u)=0x100;
        ++twc_kernel_report.log_sequence; twc_console_loading_begin();
        twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
        CHECK(twc_console_runtime_state.shows==1);
    }
    return 0;
}
static int view_preload(void)
{
    setup(); TWC_CONSOLE_R8(0x260764fcu)=1;
    TWC_CONSOLE_R8(0x060792a5u)=5;
    TWC_CONSOLE_R16(0x06097148u)=1;
    TWC_CONSOLE_R16(0x06078058u)=1;
    TWC_CONSOLE_R32(0x06078060u)=0x060086f4u;
    twc_kernel_report.phase=TWC_KERNEL_READ_DONE;
    twc_kernel_report.last_caller=0x0600870cu;
    twc_cd_status.bytes_copied=90000;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    /* Accepting VIEW arms before the original fade. Pending permission
     * survives its still-visible first part, without drawing over VIEW. */
    TWC_CONSOLE_R8(0x06079308u)=0x34;
    TWC_CONSOLE_R16(0x260ffdd4u)=0;
    tick_in_original=1;
    twc_console_loading_view(0,704,0,448,16);
    CHECK(view_calls==1 && original_scope==TWC_LOADING_MATCH);
    CHECK(view_args[0]==0 && view_args[1]==704 && view_args[2]==0);
    CHECK(view_args[3]==448 && view_args[4]==16);
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    CHECK(twc_console_runtime_state.loading_scope==TWC_LOADING_MATCH);
    TWC_CONSOLE_R16(0x260ffdd4u)=0x100;
    TWC_CONSOLE_R8(0x260ffc13u)=5;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    TWC_CONSOLE_R8(0x260ffc13u)=0;
    twc_console_runtime_tick();
    CHECK(twc_console_runtime_state.active && twc_console_runtime_state.done==0);
    CHECK(twc_console_runtime_state.start_bytes==90000);
    twc_console_runtime_tick(); CHECK(twc_console_runtime_state.done==0);
    /* The next real file starts its own baseline after the native wait. */
    twc_kernel_report.phase=TWC_KERNEL_READING;
    twc_kernel_report.last_caller=0x0603c828u;
    ++twc_kernel_report.log_sequence; twc_console_loading_begin();
    twc_cd_status.bytes_copied+=16384; twc_console_runtime_tick();
    CHECK(twc_console_runtime_state.done==16384);
    twc_kernel_report.phase=TWC_KERNEL_READ_DONE;
    TWC_CONSOLE_R16(0x260ffdd4u)=0; twc_console_runtime_tick();
    TWC_CONSOLE_R16(0x260ffdd4u)=0x100; twc_console_runtime_tick();
    CHECK(!twc_console_runtime_state.active && twc_console_runtime_state.shows==1);
    return 0;
}
static int unsafe_sgl(void)
{
    setup_match(); TWC_CONSOLE_R8(0x260ffc13u)=5;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    TWC_CONSOLE_R8(0x260ffc13u)=0; TWC_CONSOLE_R8(0x260ffc1bu)=1;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    TWC_CONSOLE_R8(0x260ffc1bu)=0; TWC_CONSOLE_R16(0x25f80004u)=0;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    TWC_CONSOLE_R16(0x25f80004u)=8; TWC_CONSOLE_STATE->screen=TWC_CONSOLE_CRT;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    TWC_CONSOLE_STATE->screen=TWC_CONSOLE_GAME;
    twc_kernel_report.phase=TWC_KERNEL_TRAPPED;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    return 0;
}
static int pause_restore(void)
{
    unsigned i,x,y;
    setup(); TWC_CONSOLE_R8(0x060764fcu)=1;
    /* Distinct words prove the exact rows and columns copied into scratch. */
    for(y=0;y<64;++y) for(x=0;x<128;++x)
        *model_cell(x,y)=(unsigned short)(1u+x+128u*y);
    memcpy(before_vram,vram,sizeof(vram));
    twc_console_pause_begin();
    i=0;
    for(y=0;y<64;++y) for(x=0;x<128;++x) {
        unsigned expected=1u+x+128u*y;
        if(y>=20 && y<32 && x>=26 && x<62) {
            CHECK(*model_cell(x,y)==0);
            CHECK(TWC_CONSOLE_R16(0x002ff000u+2u*i)==expected);
            ++i;
        } else CHECK(*model_cell(x,y)==expected);
    }
    CHECK(i==432u);
    twc_console_pause_draw(1);
    CHECK(twc_console_runtime_state.paused && memcmp(vram,before_vram,sizeof(vram)));
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    twc_console_pause_end(); CHECK(!twc_console_runtime_state.paused);
    CHECK(!memcmp(vram,before_vram,sizeof(vram)));
    for(i=864;i<sizeof(scratch);++i) CHECK(scratch[i]==0xa5);
    return 0;
}
static int join_preserves(void)
{
    unsigned result;
    setup(); TWC_CONSOLE_R16(0x06097148u)=1;
    TWC_CONSOLE_R32(0x06008e78u)=0x11111111u;
    TWC_CONSOLE_R32(0x06008e7cu)=0x22222222u;
    TWC_CONSOLE_R32(0x06008e80u)=0x33333333u;
    TWC_CONSOLE_R16(0x06096240u)=0x4000u;
    uncached_literals[0]=0x11111111u; uncached_literals[1]=0x22222222u;
    uncached_literals[2]=0x33333333u; uncached_style=0x4000u;
    result=twc_console_join_poll();
    CHECK(result==0x12345678u && join_calls==1 && !boundary_error);
    CHECK(TWC_CONSOLE_R32(0x06008e78u)==0x11111111u);
    CHECK(TWC_CONSOLE_R32(0x06008e7cu)==0x22222222u);
    CHECK(TWC_CONSOLE_R32(0x06008e80u)==0x33333333u);
    CHECK(TWC_CONSOLE_R16(0x06096240u)==0x4000u);
    return 0;
}
static int native_font(void)
{
    setup_match(); TWC_CONSOLE_R8(0x060764fcu)=1;
    TWC_CONSOLE_R16(0x06070ad4u+('L'-32u)*8u)=0x0083u;
    TWC_CONSOLE_R16(0x06070ad4u+('L'-32u)*8u+2u)=0;
    TWC_CONSOLE_R16(0x06070ad4u+('L'-32u)*8u+4u)=0x008eu;
    TWC_CONSOLE_R16(0x06070ad4u+('L'-32u)*8u+6u)=0x009au;
    twc_console_runtime_tick();
    CHECK(*model_cell(102,10)==0x83u && *model_cell(103,10)==0u);
    CHECK(*model_cell(102,11)==0x8eu && *model_cell(103,11)==0x9au);
    CHECK(*model_cell(104,10)=='O' && *model_cell(104,11)==0x100u+'O');
    CHECK(*model_cell(105,10)==0x200u+'O' && *model_cell(105,11)==0x300u+'O');
    CHECK(TWC_CONSOLE_R16(0x25f80028u)==0u);
    CHECK(TWC_CONSOLE_R16(0x25f80030u)==0xc00cu);
    return 0;
}
static int label_matches_native_width(const char *label,unsigned center,unsigned y,unsigned style)
{
    const char *p=label;
    unsigned width=0,x,mode=TWC_CONSOLE_R8(0x060764fcu);
    while(*p) {
        unsigned c=(unsigned char)*p++;
        width+=!mode || (TWC_CONSOLE_R16(0x06070ad4u+(c-32u)*8u)&0x8000u)?1u:2u;
    }
    x=center-width/2u;
    while(*label) {
        unsigned c=(unsigned char)*label++,a=0x06070ad4u+(c-32u)*8u;
        if(!mode) { CHECK(*model_cell(x++,y)==c*2u); continue; }
        CHECK(*model_cell(x,y)==((TWC_CONSOLE_R16(a)&0x7fffu)|style));
        CHECK(*model_cell(x,y+1)==(TWC_CONSOLE_R16(a+4u)|style));
        if(!(TWC_CONSOLE_R16(a)&0x8000u)) {
            CHECK(*model_cell(x+1,y)==(TWC_CONSOLE_R16(a+2u)|style));
            CHECK(*model_cell(x+1,y+1)==(TWC_CONSOLE_R16(a+6u)|style));
            ++x;
        }
        ++x;
    }
    return 0;
}
static int fixed_label_positions(void)
{
    unsigned mode;
    for(mode=0;mode<2;++mode) {
        setup_match(); TWC_CONSOLE_R8(0x060764fcu)=(unsigned char)mode;
        twc_console_runtime_tick();
        CHECK(!label_matches_native_width("LOADING",108,10,0));
        CHECK(!label_matches_native_width("PLEASE WAIT",108,16,0));
        twc_console_pause_begin(); twc_console_pause_draw(0);
        CHECK(!label_matches_native_width("PAUSED",44,21,0x7000u));
        CHECK(!label_matches_native_width("RESUME",44,25,0x7000u));
        CHECK(!label_matches_native_width("RETURN TO TITLE",44,29,0));
        twc_console_pause_draw(1);
        CHECK(!label_matches_native_width("RESUME",44,25,0));
        CHECK(!label_matches_native_width("RETURN TO TITLE",44,29,0x7000u));
    }
    return 0;
}
static int every_segment(void)
{
    unsigned n,x;
    setup_match();
    for(n=0;n<=32;++n) {
        twc_cd_status.bytes_copied=1000u+n*1024u;
        twc_console_runtime_tick();
        for(x=0;x<32;++x) CHECK(*model_cell(92+x,13)==2u*(unsigned)(x<n?'|':'.'));
    }
    CHECK(twc_console_runtime_state.ticks==33 && twc_console_runtime_state.shows==1);
    return 0;
}
int main(int argc,char **argv)
{
    if(argc!=2) return 2;
    if(!strcmp(argv[1],"state_layout")) return state_layout();
    if(!strcmp(argv[1],"progress")) return progress();
    if(!strcmp(argv[1],"hidden")) return hidden_ownership();
    if(!strcmp(argv[1],"shadow")) return shadow_restore();
    if(!strcmp(argv[1],"capa")) return early_capa();
    if(!strcmp(argv[1],"first_vblank")) return first_sgl_vblank();
    if(!strcmp(argv[1],"return")) return title_return();
    if(!strcmp(argv[1],"scope_exclusions")) return scope_exclusions();
    if(!strcmp(argv[1],"mode_scope")) return mode_scope_boundaries();
    if(!strcmp(argv[1],"selector_view")) return selector_and_interactive_view();
    if(!strcmp(argv[1],"view_restart")) return interrupted_view_restart();
    if(!strcmp(argv[1],"boot_scope")) return boot_closes_before_logo();
    if(!strcmp(argv[1],"match_scope")) return match_scope_closes();
    if(!strcmp(argv[1],"view_preload")) return view_preload();
    if(!strcmp(argv[1],"unsafe")) return unsafe_sgl();
    if(!strcmp(argv[1],"pause")) return pause_restore();
    if(!strcmp(argv[1],"join")) return join_preserves();
    if(!strcmp(argv[1],"font")) return native_font();
    if(!strcmp(argv[1],"labels")) return fixed_label_positions();
    if(!strcmp(argv[1],"segments")) return every_segment();
    return 2;
}
