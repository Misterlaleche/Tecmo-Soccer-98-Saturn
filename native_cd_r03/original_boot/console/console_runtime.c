#include "console_runtime.h"
#include "twc_console.h"
#include "../kernel.h"
#include "../backend/twc_cd.h"
#include "../arcade_draw.h"

#ifndef TWC_CONSOLE_R8
#define TWC_CONSOLE_R8(a) (*(volatile TwcConsoleU8 *)(a))
#define TWC_CONSOLE_R16(a) (*(volatile TwcConsoleU16 *)(a))
#define TWC_CONSOLE_R32(a) (*(volatile TwcConsoleU32 *)(a))
#endif
#ifndef TWC_CONSOLE_EPR
#define TWC_CONSOLE_EPR(type,a) ((type)(a))
#endif
#define R8(a) TWC_CONSOLE_R8(a)
#define R16(a) TWC_CONSOLE_R16(a)
#define R32(a) TWC_CONSOLE_R32(a)
#define SHADOW 0x260ffcc0u
#define HARDWARE 0x25f80000u
#define FONT_MODE R8(0x260764fcu)

volatile TwcConsoleRuntimeState twc_console_runtime_state
    __attribute__((section(".bss.console_runtime")));

/* Original3d000: two64x64 pages, each row128 BYTES. The second page is
 *7e000; a fictitious128-word linear row would corrupt the visible page. */
static volatile unsigned short *cell(unsigned x,unsigned y)
{
    return &R16(0x25e7c000u+y*128u+(x&63u)*2u+((x&64u)<<7));
}

/* Original3e110 uses four descriptor words per ASCII glyph. Bit15 means
 * one cell wide; otherwise two. Both game-font forms are two cells high.
 * SGL's early built-in font is8bpp at60000: ASCII*64 bytes /32 per pattern. */
static unsigned glyph(volatile unsigned short *out,unsigned c,unsigned style)
{
    unsigned a=0x26070ad4u+(c-32u)*8u;
    unsigned first=R16(a), width=(first&0x8000u)?1u:2u;
    if (!FONT_MODE) { if(out) *out=(unsigned short)(c*2u); return 1; }
    if(out) {
        out[0]=(unsigned short)((first&0x7fffu)|style);
        out[64]=(unsigned short)(R16(a+4u)|style);
        if(width==2u) {
            out[1]=(unsigned short)(R16(a+2u)|style);
            out[65]=(unsigned short)(R16(a+6u)|style);
        }
    }
    return width;
}

static void text(const char *s,unsigned center,unsigned y,unsigned style)
{
    const char *p=s;
    unsigned width=0;
    volatile unsigned short *out;
    while(*p) width+=glyph(0,(unsigned char)*p++,0);
    out=cell(center-width/2u,y);
    while(*s) out+=glyph(out,(unsigned char)*s++,style);
}

/* Every changed register restores from the CURRENT native SGL shadow.
 * No palette writes and no saved visible map: native clears during a CD
 * read or a scene change must remain authoritative. */
static const unsigned short loading_registers[][2] = {
    {0x20,1},{0x28,0},{0x30,0xc00c},{0x3a,0},{0x3c,0},
    {0x40,0x3f3e},{0x42,0x3f3e},
    {0x70,0x02b0},{0x72,0},{0x74,0},{0x76,0},
    {0x78,0},{0x7a,0x8000},{0x7c,0},{0x7e,0x8000},{0x9a,0},
    {0xc0,96},{0xc2,160},{0xc4,607},{0xc6,287},{0xd0,3},{0xd8,0},
    {0xec,0},{0xf0,0},{0xf2,0},{0xf4,0},{0xf6,0},{0xf8,7},
    {0x110,1},{0x112,1},{0x11a,255},{0x11c,128},{0x11e,256},{0,0}
};

static void registers(unsigned show)
{
    unsigned i;
    for(i=0;i<sizeof(loading_registers)/sizeof(loading_registers[0]);++i) {
        unsigned a=loading_registers[i][0];
        R16(HARDWARE+a)=(unsigned short)(show?loading_registers[i][1]:R16(SHADOW+a));
    }
    if(show) {
        R16(HARDWARE+0x28u)=FONT_MODE?0u:0x10u;
        R16(HARDWARE)=(unsigned short)(R16(SHADOW)|0x8000u);
    }
}

void twc_console_loading_begin(void)
{
    volatile TwcConsoleRuntimeState *s=&twc_console_runtime_state;
    s->start_bytes=twc_cd_status.bytes_copied;
    s->sequence=twc_kernel_report.log_sequence;
    s->done=s->total=0;
}

void twc_console_runtime_tick(void)
{
    volatile TwcConsoleRuntimeState *s=&twc_console_runtime_state;
    unsigned phase=twc_kernel_report.phase;
    /* SGL finishes VRAM/font and VDP1 setup before enabling the first IRQ.
     * Its initial sync counter can still be five at native610. Only this
     * first built-in-font phase may draw before the native black fade. */
    unsigned boot=s->sequence==1u && !FONT_MODE;
    unsigned black,show,x,y,filled,total,done;
    if (!(R16(HARDWARE+4u)&8u) || (R8(0x260ffc13u) && !boot)
        || (R8(0x260ffc1bu)&1u)) return;
    black=R16(SHADOW+0x114u)==0x100u && R16(SHADOW+0x116u)==0x100u
        && R16(SHADOW+0x118u)==0x100u && (R16(SHADOW+0x110u)&1u)
        && !(R16(SHADOW+0x112u)&1u);
    show=!s->paused && TWC_CONSOLE_STATE->screen<TWC_CONSOLE_OPTIONS
        && phase!=TWC_KERNEL_TRAPPED
        && (boot || (black && (s->active || phase==TWC_KERNEL_READING || s->sequence==1u))
            || (phase==TWC_KERNEL_READING && twc_kernel_report.last_caller==0x060051f8u));
    if(!show) {
        if(s->active) {
            registers(0); twc_console_crt_apply(); s->active=0; s->sequence=0;
        }
        return;
    }
    if(!s->active) {
        if(phase!=TWC_KERNEL_READING) s->start_bytes=twc_cd_status.bytes_copied;
        s->active=1; ++s->shows;
    }
    ++s->ticks;
    total=twc_cd_status.requested_bytes;
    done=twc_cd_status.bytes_copied-s->start_bytes;
    if(done>total) done=total;
    s->done=done; s->total=total;
    /* Same overflow-safe threshold walk as the bootstrap: no variable
     * divide helper is available in the freestanding resident kernel. */
    filled=twc_arcade_progress_cells(done,total);
    for(y=10;y<18;++y) for(x=92;x<124;++x) *cell(x,y)=0;
    text("LOADING",108,10,0);
    for(x=0;x<32;++x) glyph(cell(92+x,13),x<filled?'|':'.',0);
    text("PLEASE WAIT",108,16,0);
    registers(1);
}

/* The stopped cooperative scheduler cannot start CD work. Borrow only864
 * bytes of the2048-byte consumed TRANSFER/CD scratch, never live CAPA or
 * the original palette queue at2ff800. */
static void pause_map(unsigned save)
{
    unsigned x,y,i=0;
    for(y=20;y<32;++y) for(x=26;x<62;++x,++i) {
        if(save) { R16(0x002ff000u+i*2u)=*cell(x,y); *cell(x,y)=0; }
        else *cell(x,y)=R16(0x002ff000u+i*2u);
    }
}

void twc_console_pause_begin(void)
{ twc_console_runtime_state.paused=1; pause_map(1); }

void twc_console_pause_draw(unsigned selected)
{
    text("PAUSED",44,21,0x7000u);
    text("RESUME",44,25,selected?0u:0x7000u);
    text("RETURN TO TITLE",44,29,selected?0x7000u:0u);
}

void twc_console_pause_end(void)
{ pause_map(0); twc_console_runtime_state.paused=0; }

unsigned twc_console_join_poll(void)
{
    unsigned saved[3],i,result;
    unsigned style=R16(0x06096240u);
    unsigned text_address=R16(0x26097148u)==1u?0x06064908u:0x060648f8u;
    /* The original reads these through060...: write the same cache view.
     * Uncached writes could leave its already cached literal values stale. */
    for(i=0;i<3;++i) {
        saved[i]=R32(0x06008e78u+i*4u);
        R32(0x06008e78u+i*4u)=text_address;
    }
    R16(0x06096240u)=0x7000u;
    result=TWC_CONSOLE_EPR(unsigned (*)(void),0x06008ba0u)();
    for(i=0;i<3;++i) R32(0x06008e78u+i*4u)=saved[i];
    R16(0x06096240u)=(unsigned short)style;
    return result;
}
