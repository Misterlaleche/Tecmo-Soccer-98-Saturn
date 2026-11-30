    .section .text.twc_console_title_tail,"ax"
    .align 2
    .global _twc_console_title_tail
_twc_console_title_tail:
    mov.l .Lconsole_task1_top,r15
    mov.l .Lconsole_title_entry,r0
    jmp @r0
    nop
    .align 2
.Lconsole_task1_top:
    .long 0x060c7c00
.Lconsole_title_entry:
    .long 0x0600583c
