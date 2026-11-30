/* Native renderer with only MMIO and original call boundaries substituted. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../twc_console.h"
#include "../console_runtime.h"
#include "../../kernel.h"
#include "../../backend/twc_cd.h"

static unsigned char ram[0x100000], vram[0x80000], hardware[0x200], scratch[0x800];
static unsigned char before_vram[0x80000];
static unsigned join_calls, crt_calls, boundary_error;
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
static void (*epr_function(unsigned a))(void)
{
    if (a==0x06008ba0u) return (void (*)(void))join_original;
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

#define CHECK(C) do { if(!(C)) { fprintf(stderr,"line%d: %s\n",__LINE__,#C); return 1; } } while(0)

static int progress(void)
{
    setup(); twc_console_runtime_tick();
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
    setup(); memcpy(before_vram,vram,sizeof(vram)); twc_console_runtime_tick();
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
    setup(); twc_console_runtime_tick();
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
    setup(); twc_console_runtime_state.sequence=1;
    twc_kernel_report.phase=TWC_KERNEL_READ_DONE;
    twc_cd_status.bytes_copied=90000;
    twc_console_runtime_tick();
    CHECK(twc_console_runtime_state.active && twc_console_runtime_state.done==0);
    twc_cd_status.bytes_copied+=32768; twc_console_runtime_tick();
    CHECK(twc_console_runtime_state.done==32768);
    TWC_CONSOLE_R8(0x260764fcu)=1;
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
    setup(); twc_console_runtime_state.sequence=1;
    twc_kernel_report.phase=TWC_KERNEL_READ_DONE;
    twc_cd_status.bytes_copied=90000;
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
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    CHECK(twc_console_runtime_state.sequence==0);
    return 0;
}
static int title_return(void)
{
    setup(); TWC_CONSOLE_R16(0x260ffdd4u)=0;
    twc_kernel_report.last_caller=0x060051f8u;
    twc_console_runtime_tick(); CHECK(twc_console_runtime_state.active);
    twc_kernel_report.phase=TWC_KERNEL_READ_DONE;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    twc_console_runtime_tick(); CHECK(twc_console_runtime_state.shows==1);
    return 0;
}
static int view_preload(void)
{
    setup(); TWC_CONSOLE_R8(0x260764fcu)=1;
    twc_kernel_report.phase=TWC_KERNEL_READ_DONE;
    twc_kernel_report.last_caller=0x0600870au;
    twc_cd_status.bytes_copied=90000;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
    twc_kernel_report.last_caller=0x0600870cu;
    TWC_CONSOLE_R16(0x260ffdd4u)=0;
    twc_console_runtime_tick(); CHECK(!twc_console_runtime_state.active);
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
    setup(); TWC_CONSOLE_R8(0x260ffc13u)=5;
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
    setup(); TWC_CONSOLE_R8(0x060764fcu)=1;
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
        setup(); TWC_CONSOLE_R8(0x060764fcu)=(unsigned char)mode;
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
    setup();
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
    if(!strcmp(argv[1],"progress")) return progress();
    if(!strcmp(argv[1],"hidden")) return hidden_ownership();
    if(!strcmp(argv[1],"shadow")) return shadow_restore();
    if(!strcmp(argv[1],"capa")) return early_capa();
    if(!strcmp(argv[1],"first_vblank")) return first_sgl_vblank();
    if(!strcmp(argv[1],"return")) return title_return();
    if(!strcmp(argv[1],"view_preload")) return view_preload();
    if(!strcmp(argv[1],"unsafe")) return unsafe_sgl();
    if(!strcmp(argv[1],"pause")) return pause_restore();
    if(!strcmp(argv[1],"join")) return join_preserves();
    if(!strcmp(argv[1],"font")) return native_font();
    if(!strcmp(argv[1],"labels")) return fixed_label_positions();
    if(!strcmp(argv[1],"segments")) return every_segment();
    return 2;
}
