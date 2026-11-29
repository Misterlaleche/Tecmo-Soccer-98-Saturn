    ! Append to compiler-generated assembly, then assemble as one unit.
    ! Keeping this branch in the consumer's section fixes its 12-bit reach.
    .section .text.twc_start_edges_consume,"ax"
    .align 1
    .global _twc_start_edges_tail
    .type _twc_start_edges_tail,@function
_twc_start_edges_tail:
    ! Original 043e4 has already popped R8-R10.  Finish its epilogue.
    mov.l @r15+,r11
    mov.l @r15+,r12
    mov.l @r15+,r13
    mov.l @r15+,r14
    ! The original call's PR is intact.  The C leaf returns to that caller.
    bra _twc_start_edges_consume
    nop
    .size _twc_start_edges_tail,.-_twc_start_edges_tail
