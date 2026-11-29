    .section .text
    .align 2
    .global _twc_call_original_importer
    .type _twc_call_original_importer, @function

! unsigned twc_call_original_importer(TwcNativeCall *call)
! Original importers obey the SH C r4/r5/r6 parameter and r8-r14 preserve rules.
! This wrapper additionally records/restores GBR and SR and checks the same SP
! before and after the original call. Interrupts remain enabled for Jo's DMA.
_twc_call_original_importer:
    mov.l   r8,@-r15
    sts.l   pr,@-r15
    stc.l   sr,@-r15
    stc.l   gbr,@-r15
    mov     r4,r8
    stc     gbr,r0
    mov.l   r0,@(16,r8)
    mov     r15,r0
    mov.l   r0,@(24,r8)
    stc     sr,r0
    mov.l   r0,@(32,r8)
    mov.l   @r8,r1
    mov.l   @(4,r8),r4
    mov.l   @(8,r8),r5
    mov.l   @(12,r8),r6
    jsr     @r1
    nop
    mov.l   r0,@(40,r8)
    stc     gbr,r1
    mov.l   r1,@(20,r8)
    mov     r15,r1
    mov.l   r1,@(28,r8)
    stc     sr,r1
    mov.l   r1,@(36,r8)
    ldc.l   @r15+,gbr
    ldc.l   @r15+,sr
    lds.l   @r15+,pr
    mov.l   @r15+,r8
    rts
    nop
    .size _twc_call_original_importer, .-_twc_call_original_importer

    .align 2
    .global _twc_import_arithmetic_shift
    .type _twc_import_arithmetic_shift, @function
! Original compiler helper ABI: R0=value, R1=count. The validated resources all
! use count=1. This bounded 0..31 bridge preserves every register except R0/R1
! and T; unsupported counts return zero. No C ABI wrapper can implement R0/R1.
_twc_import_arithmetic_shift:
    mov.l   r2,@-r15
    mov     #31,r2
    cmp/hi  r2,r1
    bt      .Lbad_shift
    tst     r1,r1
    bt      .Lshift_done
.Lshift_loop:
    shar    r0
    dt      r1
    bf      .Lshift_loop
.Lshift_done:
    rts
    mov.l   @r15+,r2
.Lbad_shift:
    mov     #0,r0
    bra     .Lshift_done
    nop
    .size _twc_import_arithmetic_shift, .-_twc_import_arithmetic_shift
