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
static unsigned char before_vram[0x80000], before_hardware[0x200];
static unsigned observe_video, tvmd_changed;

/* Optional historical entries let this regression execute the old renderer
 * before its removal, and catch its reintroduction without retaining its API. */
extern void twc_console_loading_begin(void) __attribute__((weak));
extern void twc_console_runtime_tick(void) __attribute__((weak));
extern void twc_console_loading_mode(unsigned mode) __attribute__((weak));
extern void twc_console_loading_view(unsigned x,unsigned width,unsigned y,unsigned height,unsigned frames)
    __attribute__((weak));

static void observe_tvmd(void)
{
    unsigned short value;
    memcpy(&value,hardware,sizeof(value));
    if(observe_video && value!=0x81c3u) tvmd_changed=1;
}
static unsigned join_calls, boundary_error;
/* Existing native cache lines do not observe an uncached-alias write.
 * Only these mutable original literals/style need a separate model view. */
static unsigned uncached_literals[3];
static unsigned short uncached_style;
volatile TwcKernelReport twc_kernel_report;
TwcCdReport twc_cd_status;

static void *regptr(unsigned a)
{
    observe_tvmd();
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
    (void)mode;
}
static void view_original(unsigned x,unsigned width,unsigned y,unsigned height,unsigned frames)
{
    (void)x; (void)width; (void)y; (void)height; (void)frames;
}
static void (*epr_function(unsigned a))(void)
{
    if (a==0x06008ba0u) return (void (*)(void))join_original;
    if (a==0x0603c7e0u) return (void (*)(void))mode_original;
    if (a==0x0600a19cu) return (void (*)(void))view_original;
    fprintf(stderr,"unexpected original call %08x\n",a); abort();
}
#define TWC_CONSOLE_EPR(type,a) ((type)epr_function(a))
void twc_console_crt_apply(void) { }

#ifndef TWC_RUNTIME_SOURCE
#define TWC_RUNTIME_SOURCE "../console_runtime.c"
#endif
#include TWC_RUNTIME_SOURCE

static unsigned short *model_cell(unsigned x,unsigned y)
{ return (unsigned short *)(vram+0x7c000u+128u*y+2u*(x&63u)+(x>=64u?0x2000u:0)); }

static void setup(void)
{
    unsigned i;
    observe_video=tvmd_changed=0;
    memset(ram,0,sizeof(ram)); memset(vram,0x5a,sizeof(vram));
    memset(hardware,0,sizeof(hardware)); memset(scratch,0xa5,sizeof(scratch));
    memset((void *)&twc_kernel_report,0,sizeof(twc_kernel_report));
    memset(&twc_cd_status,0,sizeof(twc_cd_status));
    memset((void *)&twc_console_runtime_state,0,sizeof(twc_console_runtime_state));
    join_calls=boundary_error=0;
    TWC_CONSOLE_STATE->magic=TWC_CONSOLE_MAGIC;
    TWC_CONSOLE_R16(0x25f80004u)=8u;
    /* Values observed in frozen native match states, including interlace. */
    TWC_CONSOLE_R16(0x260ffcc0u)=0x81c3u;
    TWC_CONSOLE_R16(0x25f80000u)=0x81c3u;
    TWC_CONSOLE_R16(0x260ffce0u)=0x1013u;
    TWC_CONSOLE_R16(0x25f80020u)=0x1013u;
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
}

#define CHECK(C) do { if(!(C)) { fprintf(stderr,"line%d: %s\n",__LINE__,#C); return 1; } } while(0)

static int state_layout(void)
{
    CHECK(sizeof(TwcConsoleRuntimeState)==32);
    CHECK(offsetof(TwcConsoleRuntimeState,paused)==4);
    CHECK(offsetof(TwcConsoleRuntimeState,start_bytes)==16);
    CHECK(offsetof(TwcConsoleRuntimeState,loading_scope)==20);
    CHECK(offsetof(TwcConsoleRuntimeState,done)==24);
    CHECK(offsetof(TwcConsoleRuntimeState,total)==28);
    return 0;
}

/* A native read/black frame must retain the SGL video state. This catches
 * the former overlay's TVMD reset, BGON=1 and text-map writes; it does not
 * model physical scanout or assert that Saturn timing has been validated. */
static int native_load_preserves_video(unsigned route)
{
    void (*volatile begin)(void)=twc_console_loading_begin;
    void (*volatile tick)(void)=twc_console_runtime_tick;
    void (*volatile mode)(unsigned)=twc_console_loading_mode;
    void (*volatile view)(unsigned,unsigned,unsigned,unsigned,unsigned)=twc_console_loading_view;
    unsigned i;
    setup();
    twc_kernel_report.log_sequence=route?2u:1u;
    TWC_CONSOLE_R8(0x060764fcu)=route?1u:0u;
    TWC_CONSOLE_R8(0x060792a5u)=route?5u:0u;
    TWC_CONSOLE_R16(0x06097148u)=route==1u?3u:1u;
    if(!route) TWC_CONSOLE_R8(0x260ffc13u)=5;
    memcpy(before_vram,vram,sizeof(vram));
    memcpy(before_hardware,hardware,sizeof(hardware));
    observe_video=1;
    if(begin) begin();
    if(route==1u && mode) mode(0);
    if(route==2u && view) view(0,704,0,448,16);
    for(i=0;i<3;++i) {
        twc_cd_status.bytes_copied+=8192u;
        if(i==2u) twc_kernel_report.phase=TWC_KERNEL_READ_DONE;
        if(tick) tick();
    }
    observe_tvmd(); observe_video=0;
    if(tvmd_changed || memcmp(hardware,before_hardware,sizeof(hardware))
            || memcmp(vram,before_vram,sizeof(vram))) {
        fprintf(stderr,"native load route %u altered video: transient TVMD=%u, "
                "final TVMD=%04x, BGON=%04x (expected1013), VRAM changed=%u\n",
                route,tvmd_changed,TWC_CONSOLE_R16(0x25f80000u),
                TWC_CONSOLE_R16(0x25f80020u),
                memcmp(vram,before_vram,sizeof(vram))!=0);
        return 1;
    }
    CHECK(!twc_console_runtime_state.active && !twc_console_runtime_state.paused);
    CHECK(!twc_console_runtime_state.shows && !twc_console_runtime_state.ticks);
    CHECK(!twc_console_runtime_state.start_bytes && !twc_console_runtime_state.loading_scope);
    CHECK(!twc_console_runtime_state.done && !twc_console_runtime_state.total);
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
    setup(); TWC_CONSOLE_R8(0x060764fcu)=1;
    TWC_CONSOLE_R16(0x06070ad4u+('P'-32u)*8u)=0x0083u;
    TWC_CONSOLE_R16(0x06070ad4u+('P'-32u)*8u+2u)=0;
    TWC_CONSOLE_R16(0x06070ad4u+('P'-32u)*8u+4u)=0x008eu;
    TWC_CONSOLE_R16(0x06070ad4u+('P'-32u)*8u+6u)=0x009au;
    twc_console_pause_draw(0);
    CHECK(*model_cell(38,21)==0x7083u && *model_cell(39,21)==0x7000u);
    CHECK(*model_cell(38,22)==0x708eu && *model_cell(39,22)==0x709au);
    CHECK(*model_cell(40,21)==(0x7000u|'A') && *model_cell(40,22)==(0x7100u+'A'));
    CHECK(*model_cell(41,21)==(0x7200u+'A') && *model_cell(41,22)==(0x7300u+'A'));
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
        setup(); TWC_CONSOLE_R8(0x060764fcu)=(unsigned char)mode;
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
int main(int argc,char **argv)
{
    if(argc!=2) return 2;
    if(!strcmp(argv[1],"state_layout")) return state_layout();
    if(!strcmp(argv[1],"boot_video")) return native_load_preserves_video(0);
    if(!strcmp(argv[1],"match_video")) return native_load_preserves_video(1);
    if(!strcmp(argv[1],"view_video")) return native_load_preserves_video(2);
    if(!strcmp(argv[1],"pause")) return pause_restore();
    if(!strcmp(argv[1],"join")) return join_preserves();
    if(!strcmp(argv[1],"font")) return native_font();
    if(!strcmp(argv[1],"labels")) return fixed_label_positions();
    return 2;
}
