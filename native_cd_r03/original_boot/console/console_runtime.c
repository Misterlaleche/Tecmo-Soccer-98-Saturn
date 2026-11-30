#include "console_runtime.h"
#include "twc_console.h"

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

/* The pause labels have guarded EPR metrics. Packed low/high bytes
 * hold their exact left columns for built-in/native font, respectively. */
static void text(const char *s,unsigned position,unsigned y,unsigned style)
{
    unsigned x=position&255u;
    volatile unsigned short *out;
    if(FONT_MODE) x=position>>8;
    out=cell(x,y);
    while(*s) out+=glyph(out,(unsigned char)*s++,style);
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
