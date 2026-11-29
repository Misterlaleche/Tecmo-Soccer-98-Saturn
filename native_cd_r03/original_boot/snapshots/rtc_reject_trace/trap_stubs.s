    .section .text.traps,"ax"
    .align 2
    .global _twc_service_stubs
_twc_service_stubs:
    /* Same order as kernel.c observed_slots. Slot indices are the original
       (address-06000600)/4, so terminal records retain original slot identity. */
    .irp index,4,10,12,13,15,16,17,24,25,26,27,29,34
    mov.l r0,@-r15
    mov #\index,r0
    bra .Lservice_trap
    nop
    .endr
    .global _twc_service_stubs_end
_twc_service_stubs_end:
.Lservice_trap:
    mov.l r1,@-r15
    mov.l r2,@-r15
    mov.l .Lreport,r1
    shll2 r0
    mov.l .Loriginal_base,r2
    add r2,r0
    mov.l r0,@(20,r1)
    sts pr,r2
    mov.l r2,@(24,r1)
    add #-4,r2
    mov.l r2,@(28,r1)
    stc sr,r2
    mov.l r2,@(32,r1)
    mov r15,r2
    add #12,r2
    mov.l r2,@(36,r1)
    stc gbr,r2
    mov.l r2,@(40,r1)
    stc vbr,r2
    mov.l r2,@(44,r1)
    mov.l r4,@(48,r1)
    mov.l r5,@(52,r1)
    mov.l r6,@(56,r1)
    mov.l r7,@(60,r1)
    add #64,r1
    mov.l @(8,r15),r2
    mov.l r2,@r1
    mov.l @(4,r15),r2
    mov.l r2,@(4,r1)
    mov.l @r15,r2
    mov.l r2,@(8,r1)
    mov.l r3,@(12,r1)
    add #-64,r1
    mov #0xf0,r0
    extu.b r0,r0
    ldc r0,sr
    mov #0xff,r0
    extu.b r0,r0
    mov.l r0,@(12,r1)
    .global _twc_service_terminal
_twc_service_terminal:
    bra _twc_service_terminal
    nop
    .align 2
.Lreport: .long _twc_kernel_report
.Loriginal_base: .long 0x06000600

    .section .text.stv_wrappers,"ax"
    .align 2
    .global _twc_service660
_twc_service660:
    mov.l r0,@-r15
    mov.l r1,@-r15
    mov.l .Lcount660,r0
    mov.l @r0,r1
    add #1,r1
    mov.l r1,@r0
    mov.l @r15+,r1
    mov.l .Ltarget660,r0
    jmp @r0
    mov.l @r15+,r0
    .align 2
.Ltarget660: .long _twc_stv_copy20
.Lcount660: .long _twc_stv_call_counts+0
    .global _twc_service668
_twc_service668:
    mov.l r0,@-r15
    mov.l r1,@-r15
    mov.l .Lcount668,r0
    mov.l @r0,r1
    add #1,r1
    mov.l r1,@r0
    mov.l @r15+,r1
    mov.l .Ltarget668,r0
    jmp @r0
    mov.l @r15+,r0
    .align 2
.Ltarget668: .long _twc_stv_queue_pop
.Lcount668: .long _twc_stv_call_counts+4
    .global _twc_service66c
_twc_service66c:
    mov.l r0,@-r15
    mov.l r1,@-r15
    mov.l .Lcount66c,r0
    mov.l @r0,r1
    add #1,r1
    mov.l r1,@r0
    mov.l @r15+,r1
    mov.l .Ltarget66c,r0
    jmp @r0
    mov.l @r15+,r0
    .align 2
.Ltarget66c: .long _twc_stv_copy4
.Lcount66c: .long _twc_stv_call_counts+8
    .global _twc_service634
_twc_service634:
    mov.l r0,@-r15
    mov.l r1,@-r15
    mov.l .Lcount634,r0
    mov.l @r0,r1
    add #1,r1
    mov.l r1,@r0
    mov.l @r15+,r1
    mov.l .Ltarget634,r0
    jmp @r0
    mov.l @r15+,r0
    .align 2
.Ltarget634: .long _twc_stv_copy8
.Lcount634: .long _twc_stv_call_counts+12
