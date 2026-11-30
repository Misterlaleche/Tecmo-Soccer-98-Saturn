    .section .text.twc_demo_stop,"ax"
    .align 2
    .global _twc_demo_stop_then_cleanup
_twc_demo_stop_then_cleanup:
    ! The original natural demo exit called cleanup directly. Preserve its
    ! return PR and exact task stack before tail-calling the yielding cleanup.
    sts.l pr,@-r15
    mov.l .Lstop,r0
    jsr @r0
    nop
    lds.l @r15+,pr
    mov.l .Lcleanup,r0
    jmp @r0
    nop
    .align 2
.Lstop:
    .long 0x06004a08
.Lcleanup:
    .long 0x06006df2
