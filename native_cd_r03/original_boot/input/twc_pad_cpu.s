    .section .text.twc_pad_cpu,"ax"
    .align 2
    .global _twc_pad_irq_lock
    .type _twc_pad_irq_lock,@function
_twc_pad_irq_lock:
    stc sr,r0
    mov r0,r1
    mov #-16,r2
    extu.b r2,r2
    or r2,r1
    ldc r1,sr
    rts
    nop
    .size _twc_pad_irq_lock,.-_twc_pad_irq_lock

    .global _twc_pad_irq_restore
    .type _twc_pad_irq_restore,@function
_twc_pad_irq_restore:
    ldc r4,sr
    rts
    nop
    .size _twc_pad_irq_restore,.-_twc_pad_irq_restore

    .global _twc_pad_settle
    .type _twc_pad_settle,@function
_twc_pad_settle:
    ! Even counting each DT and BF as only one cycle,32 iterations exceed64
    ! cycles: >2 microseconds at the Saturn's28.6364MHz maximum master clock.
    ! Actual taken-branch cost and call overhead only lengthen this interval.
    mov #32,r0
.Lsettle:
    dt r0
    bf .Lsettle
    rts
    nop
    .size _twc_pad_settle,.-_twc_pad_settle
