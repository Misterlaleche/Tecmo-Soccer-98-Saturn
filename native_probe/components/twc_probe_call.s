    .section .text
    .align 2
    .global _twc_probe_call_original
    .type _twc_probe_call_original, @function

! uint32_t twc_probe_call_original(entry=r4, scratch_gbr=r5, trace=r6)
! Restricted to the two fingerprint-verified leaf snippets in this component.
! The original functions use r0-r2 only, with no external calls or stack use.
! We still save trace (r6) across the call, in addition to PR, SR and GBR.
! r8-r14 are never touched. Both trace snapshots use the same caller SP.
_twc_probe_call_original:
    stc     gbr,r0
    mov.l   r0,@r6
    mov     r15,r0
    mov.l   r0,@(8,r6)
    stc     sr,r0
    mov.l   r0,@(16,r6)

    sts.l   pr,@-r15
    stc.l   sr,@-r15
    stc.l   gbr,@-r15
    mov.l   r6,@-r15

! Mask ordinary interrupts before selecting the temporary GBR.
    stc     sr,r0
    or      #0xf0,r0
    ldc     r0,sr
    ldc     r5,gbr
    jsr     @r4
    nop

    mov     r0,r1
    mov.l   @r15+,r6
    ldc.l   @r15+,gbr
    ldc.l   @r15+,sr
    lds.l   @r15+,pr

    stc     gbr,r2
    mov.l   r2,@(4,r6)
    mov     r15,r2
    mov.l   r2,@(12,r6)
    stc     sr,r2
    mov.l   r2,@(20,r6)
    rts
    mov     r1,r0
    .size _twc_probe_call_original, .-_twc_probe_call_original
