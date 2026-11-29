    .section .text.entry,"ax"
    .align 2
    .global _twc_kernel_entry
    .type _twc_kernel_entry,@function
_twc_kernel_entry:
    mov.l .Lboot,r0
    jmp @r0
    nop
    nop
.Lboot:
    .long _twc_kernel_boot
    .size _twc_kernel_entry,.-_twc_kernel_entry
