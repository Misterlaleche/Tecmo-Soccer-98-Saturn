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
    if (!FONT_MODE) { *out=(unsigned short)(c*2u); return 1; }
    {
        out[0]=(unsigned short)((first&0x7fffu)|style);
        out[64]=(unsigned short)(R16(a+4u)|style);
        if(width==2u) {
            out[1]=(unsigned short)(R16(a+2u)|style);
            out[65]=(unsigned short)(R16(a+6u)|style);
        }
    }
    return width;
}

/* The five fixed labels have guarded EPR metrics. Packed low/high bytes
 * hold their exact left columns for built-in/native font, respectively. */
static void text(const char *s,unsigned position,unsigned y,unsigned style)
{
    unsigned x=position&255u;
    volatile unsigned short *out;
    if(FONT_MODE) x=position>>8;
    out=cell(x,y);
    while(*s) out+=glyph(out,(unsigned char)*s++,style);
}

/* Every changed register restores from the CURRENT native SGL shadow.
 * No palette writes and no saved visible map: native clears during a CD
 * read or a scene change must remain authoritative. */
/* Halfword offsets fit in one byte. Preserve the original write order. */
static const unsigned char loading_offsets[] = {
    0x10,0x14,0x18,0x1d,0x1e,0x20,0x21,
    0x38,0x39,0x3a,0x3b,0x3c,0x3d,0x3e,0x3f,0x4d,
    0x60,0x61,0x62,0x63,0x68,0x6c,
    0x76,0x78,0x79,0x7a,0x7b,0x7c,0x88,0x89,0x8d,0x8e,0x8f,0
};
static const unsigned short loading_values[] = {
    1,0,0xc00c,0,0,0x3f3e,0x3f3e,
    0x02b0,0,0,0,0,0x8000,0,0x8000,0,
    96,160,607,287,3,0,
    0,0,0,0,0,7,1,1,255,128,256,0
};

static void registers(unsigned show)
{
    unsigned i;
    for(i=0;i<sizeof(loading_offsets);++i) {
        unsigned a=loading_offsets[i]*2u;
        R16(HARDWARE+a)=(unsigned short)(show?loading_values[i]:R16(SHADOW+a));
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
    s->done=s->total=0;
    if(twc_kernel_report.log_sequence==1u) s->loading_scope=TWC_LOADING_BOOT;
}

/* Only the audited mode-call pools use this wrapper. Modes1/2 precede
 * selector/VIEW and cancel a pending match, including a late P2 restart.
 * Mode0 follows confirmed selection: fresh one-player VIEW still has no
 * retained choice, while two players and later rounds enter the match. */
void twc_console_loading_mode(unsigned mode)
{
    twc_console_runtime_state.loading_scope=
        !mode && R8(0x260792a5u)==5u
        && (R16(0x26097148u)==3u || R8(0x26079308u)) ? TWC_LOADING_MATCH : TWC_LOADING_NONE;
    TWC_CONSOLE_EPR(void (*)(unsigned),0x0603c7e0u)(mode);
}

/* Pool890c is reached only after VIEW has accepted and stored the choice.
 * Forward all five original arguments, including the native stack word. */
void twc_console_loading_view(unsigned x,unsigned width,unsigned y,unsigned height,unsigned frames)
{
    twc_console_runtime_state.loading_scope=TWC_LOADING_MATCH;
    TWC_CONSOLE_EPR(void (*)(unsigned,unsigned,unsigned,unsigned,unsigned),0x0600a19cu)
        (x,width,y,height,frames);
}

void twc_console_runtime_tick(void)
{
    volatile TwcConsoleRuntimeState *s=&twc_console_runtime_state;
    unsigned phase=twc_kernel_report.phase;
    /* SGL finishes VRAM/font and VDP1 setup before enabling the first IRQ.
     * Its initial sync counter can still be five at native610. Only this
     * first built-in-font phase may draw before the native black fade. */
    unsigned boot=twc_kernel_report.log_sequence==1u && !FONT_MODE;
    unsigned black,show,x,y,filled,total,done;
    if (!(R16(HARDWARE+4u)&8u) || (R8(0x260ffc13u) && !boot)
        || (R8(0x260ffc1bu)&1u)) return;
    black=R16(SHADOW+0x114u)==0x100u && R16(SHADOW+0x116u)==0x100u
        && R16(SHADOW+0x118u)==0x100u && (R16(SHADOW+0x110u)&1u)
        && !(R16(SHADOW+0x112u)&1u);
    /* The first Tecmo task closes boot permanently. Match permission ends
     * on the first fade-in after display, or when its scene is left; an
     * armed fade-out must remain pending until it actually becomes black. */
    if(s->loading_scope==TWC_LOADING_BOOT) {
        if(R32(0x26078040u)==0x06005270u) s->loading_scope=TWC_LOADING_NONE;
    } else if(R8(0x260792a5u)!=5u || (s->active && !black))
        s->loading_scope=TWC_LOADING_NONE;
    show=!s->paused && TWC_CONSOLE_STATE->screen<TWC_CONSOLE_OPTIONS
        && phase!=TWC_KERNEL_TRAPPED
        && s->loading_scope && (boot || black);
    if(!show) {
        if(s->active) {
            registers(0); twc_console_crt_apply(); s->active=0;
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
    text("LOADING",0x6669u,10,0);
    for(x=0;x<32;++x) glyph(cell(92+x,13),x<filled?'|':'.',0);
    text("PLEASE WAIT",0x6267u,16,0);
    registers(1);
}

/* The stopped cooperative scheduler cannot start CD work. Borrow only864
 * bytes of the2048-byte consumed TRANSFER/CD scratch, never live CAPA or
 * the original palette queue at2ff800. */
static void pause_map(unsigned save)
{
    unsigned x,y,i=0;
    for(y=20;y<32;++y) {
        volatile unsigned short *row=cell(26,y);
        for(x=0;x<36;++x,++i) {
            if(save) { R16(0x002ff000u+i*2u)=row[x]; row[x]=0; }
            else row[x]=R16(0x002ff000u+i*2u);
        }
    }
}

void twc_console_pause_begin(void)
{ twc_console_runtime_state.paused=1; pause_map(1); }

void twc_console_pause_draw(unsigned selected)
{
    text("PAUSED",0x2629u,21,0x7000u);
    text("RESUME",0x2629u,25,selected?0u:0x7000u);
    text("RETURN TO TITLE",0x1f25u,29,selected?0x7000u:0u);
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
