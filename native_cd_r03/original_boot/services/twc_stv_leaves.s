! Three bounded SH2 service leaves, decoded from the user's verified JP BIOS.
! Mapping: CPU ROM 0x30000 -> runtime 0x06000c00.
! See test_contract.py and README.md for source identity and equivalence checks.
! Linker symbol _twc_stv_window maps original 0x06000600 to private storage.
! No unknown BIOS service, initial state, or event producer is synthesized.

    .section .text.twc_stv_leaves,"ax"
    .align 2
    .global _twc_stv_copy20
    .type _twc_stv_copy20,@function
_twc_stv_copy20:
    mov.l .Lsnapshot,r5
    mov r4,r6
    mov #20,r4
.Lcopy20_loop:
    add #-2,r4
    mov.b @r5+,r1
    mov.b r1,@r6
    add #1,r6
    mov.b @r5+,r1
    mov r6,r3
    add #1,r6
    tst r4,r4
    bf/s .Lcopy20_loop
    mov.b r1,@r3
    rts
    nop
    .size _twc_stv_copy20,.-_twc_stv_copy20
    .align 2
.Lsnapshot:
    .long _twc_stv_window+0x140

    .align 2
    .global _twc_stv_queue_pop
    .type _twc_stv_queue_pop,@function
_twc_stv_queue_pop:
    mov.l .Lqueue_base,r5
    mov #0x5e,r0
    mov.b @(r0,r5),r4
    mov #0x5f,r0
    mov.b @(r0,r5),r3
    cmp/eq r3,r4
    bf .Lqueue_nonempty
    rts
    mov #0,r0
.Lqueue_nonempty:
    mov r4,r0
    add #1,r0
    and #15,r0
    mov #0x5e,r1
    add r5,r1
    mov.b r0,@r1
    mov r5,r0
    add #0x70,r0
    mov.b @(r0,r4),r0
    rts
    nop
    .size _twc_stv_queue_pop,.-_twc_stv_queue_pop
    .align 2
.Lqueue_base:
    .long _twc_stv_window+0x100

    .align 2
    .global _twc_stv_copy4
    .type _twc_stv_copy4,@function
_twc_stv_copy4:
    mov r4,r6
    mov.l .Lsession_flags,r5
    mov #4,r4
.Lcopy4_loop:
    add #-2,r4
    mov.b @r6+,r1
    mov.b r1,@r5
    add #1,r5
    mov.b @r6+,r1
    mov r5,r3
    add #1,r5
    tst r4,r4
    bf/s .Lcopy4_loop
    mov.b r1,@r3
    rts
    nop
    .size _twc_stv_copy4,.-_twc_stv_copy4
    .align 2
.Lsession_flags:
    .long _twc_stv_window+0x228
