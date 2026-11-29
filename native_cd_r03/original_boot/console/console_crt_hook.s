    .section .text.twc_crt_vdp1_hook,"ax"
    .align 2
    .global _twc_crt_vdp1_hook
_twc_crt_vdp1_hook:
    sts.l pr,@-r15
    mov.l r3,@-r15
    mov.l r4,@-r15
    mov.l r5,@-r15
    sts.l mach,@-r15
    sts.l macl,@-r15
    mov.l .Lpublish,r0
    jsr @r0
    nop
    lds.l @r15+,macl
    lds.l @r15+,mach
    mov.l @r15+,r5
    mov.l @r15+,r4
    mov.l @r15+,r3
    lds.l @r15+,pr
    add #-4,r4
    mov.l .Lshadow,r6
    mov.l .Ldestination,r7
    mov.l .Lresume,r0
    jmp @r0
    nop
    .align 2
.Lpublish:
    .long _twc_console_vdp1_publish
.Lshadow:
    .long 0x060ffefc
.Ldestination:
    .long 0x25c00020
.Lresume:
    .long 0x0606435c
