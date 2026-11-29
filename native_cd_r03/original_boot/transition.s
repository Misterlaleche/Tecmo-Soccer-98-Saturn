    .section .text.transfer
    .align 2
    .global twc_transition_entry
twc_transition_entry:
    mov #0xf0,r0
    extu.b r0,r0
    ldc r0,sr
    mov.l .Lstack,r15
    mov.l .Lccr,r1
    mov #0x10,r0
    mov.b r0,@r1
    nop
    nop
    nop
    nop
    mov.l .Lreport,r7
    mov #4,r0
    mov.l r0,@(8,r7)
    mov.l .Lstage,r4
    mov.l .Ldestination,r5
    mov.l .Lwords,r6
.Lcopy:
    mov.l @r4+,r0
    mov.l r0,@r5
    dt r6
    bf/s .Lcopy
    add #4,r5
    mov #5,r0
    mov.l r0,@(8,r7)
    mov.l .Lkernel,r0
    jmp @r0
    nop
    .align 2
.Lstack: .long 0x002fef00
.Lccr: .long 0xfffffe92
.Lreport: .long 0x002fe000
.Lstage: .long 0x00200000
.Ldestination: .long 0x06004000
.Lwords: .long 0x0003e000
.Lkernel: .long 0x06000d00
