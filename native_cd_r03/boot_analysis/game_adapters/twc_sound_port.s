    .section .text.twc_sound_port_bridge,"ax"
    .align 2
    .global _twc_sound_port_bridge
    .type _twc_sound_port_bridge,@function
_twc_sound_port_bridge:
    /* Replaces MOV.B R0,@R1 at two call sites. Their existing delay slot
       writes R0 to the relocated ST-V PDR2 software shadow. The original
       function already saved its caller PR; our JSR's return is preserved. */
    sts.l pr,@-r15
    stc.l sr,@-r15
    sts.l mach,@-r15
    sts.l macl,@-r15
    mov.l r0,@-r15
    mov.l r1,@-r15
    mov.l r2,@-r15
    mov.l r3,@-r15
    mov.l r4,@-r15
    mov.l r5,@-r15
    mov.l r6,@-r15
    mov.l r7,@-r15
    mov r0,r4
    mov.l .Lsound_command,r0
    jsr @r0
    nop
    mov.l @r15+,r7
    mov.l @r15+,r6
    mov.l @r15+,r5
    mov.l @r15+,r4
    mov.l @r15+,r3
    mov.l @r15+,r2
    mov.l @r15+,r1
    mov.l @r15+,r0
    lds.l @r15+,macl
    lds.l @r15+,mach
    ldc.l @r15+,sr
    lds.l @r15+,pr
    rts
    nop
    .align 2
.Lsound_command: .long _twc_sound_port_command
    .size _twc_sound_port_bridge,.-_twc_sound_port_bridge
