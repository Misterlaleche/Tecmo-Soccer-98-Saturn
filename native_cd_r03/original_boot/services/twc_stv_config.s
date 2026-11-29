! Optional slot634: verified JP BIOS CPU ROM4dc0,48 instruction bytes.
! Direct instruction-equivalent expression; only state literals are relocated.
! This copies existing profile state. It does not invent or initialize it.
    .section .text.twc_stv_config,"ax"
    .align 2
    .global _twc_stv_copy8
    .type _twc_stv_copy8,@function
_twc_stv_copy8:
    mov.l .Lgame_index,r6
    mov.b @r6,r6
    mov r6,r3
    shll r6
    shll2 r3
    shll r3
    add r3,r6
    exts.b r6,r6
    mov.l .Lconfig_table,r2
    add r2,r6
    add #2,r6
    mov #8,r5
.Lcopy8_loop:
    mov.b @r6+,r1
    add #-2,r5
    mov.b r1,@r4
    add #1,r4
    mov.b @r6+,r1
    mov r4,r3
    add #1,r4
    tst r5,r5
    bf/s .Lcopy8_loop
    mov.b r1,@r3
    rts
    nop
    .size _twc_stv_copy8,.-_twc_stv_copy8
    .align 2
.Lgame_index:
    .long _twc_stv_window+0x050
.Lconfig_table:
    .long _twc_stv_window+0x19c
