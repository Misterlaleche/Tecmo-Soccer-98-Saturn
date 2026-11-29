    .section .text
    .align 2
    .global twc_transition_entry
    .global twc_first_service_trap
    .global twc_terminal_loop

! One-way transition. No caller return. Quiesce is completed and recorded by C.
! Entire blob executes in owned LWRAM [002f0000,002f1000).
twc_transition_entry:
    mov     #0xf0,r0
    extu.b  r0,r0
    ldc     r0,sr
    mov.l   .Lstack,r15
    mov.l   .Lccr,r1
    mov     #0x10,r0
    mov.b   r0,@r1              ! Purge and disable cache before copy/fetch.
    nop
    nop
    nop
    nop
    mov.l   .Lreport,r7
    mov     #4,r0
    mov.l   r0,@(8,r7)
    mov.l   .Lstage,r4
    mov.l   .Lprogram,r5
    mov.l   .Lcopy_words,r6
.Lcopy:
    mov.l   @r4+,r0
    mov.l   r0,@r5
    dt      r6
    bf/s    .Lcopy
    add     #4,r5

! A5 prefill gives the original clear loops a measurable nonzero input.
! No byte below 06004000 is written by this transition or original clear.
    mov.l   .Lbss,r4
    mov.l   .Lbss_words,r6
    mov.l   .Lsentinel,r0
.Lfill_bss:
    mov.l   r0,@r4
    dt      r6
    bf/s    .Lfill_bss
    add     #4,r4
    mov.l   .Lvdp,r4
    mov.l   .Lvdp_words,r6
.Lfill_vdp:
    mov.l   r0,@r4
    dt      r6
    bf/s    .Lfill_vdp
    add     #4,r4
    mov     #5,r0
    mov.l   r0,@(8,r7)
    mov.l   .Lprogram,r0
    jmp     @r0
    nop
    .align 2
.Lstack:        .long 0x002ff000
.Lccr:          .long 0xfffffe92
.Lreport:       .long 0x002f1000
.Lstage:        .long 0x00200000
.Lprogram:      .long 0x06004000
.Lcopy_words:   .long 0x0001c934
.Lbss:          .long 0x060764d0
.Lbss_words:    .long 0x000226cc
.Lvdp:          .long 0x05c00000
.Lvdp_words:    .long 0x00030000
.Lsentinel:     .long 0xa5a5a5a5

    .org 0x200
! Reached by original JSR at0600402e. Save state before using any registers.
twc_first_service_trap:
    mov.l   r7,@-r15
    mov.l   .Lregs,r7
    mov.l   r0,@r7
    mov.l   r1,@(4,r7)
    mov.l   r2,@(8,r7)
    mov.l   r3,@(12,r7)
    mov.l   r4,@(16,r7)
    mov.l   r5,@(20,r7)
    mov.l   r6,@(24,r7)
    mov.l   r8,@(32,r7)
    mov.l   r9,@(36,r7)
    mov.l   r10,@(40,r7)
    mov.l   r11,@(44,r7)
    mov.l   r12,@(48,r7)
    mov.l   r13,@(52,r7)
    mov.l   r14,@(56,r7)
    mov     r15,r0
    add     #4,r0
    mov.l   r0,@(60,r7)
    mov.l   @r15+,r0
    mov.l   r0,@(28,r7)
    add     #64,r7
    sts     pr,r0
    mov.l   r0,@r7
    stc     sr,r0
    mov.l   r0,@(4,r7)
    stc     gbr,r0
    mov.l   r0,@(8,r7)
    stc     vbr,r0
    mov.l   r0,@(12,r7)
    sts     mach,r0
    mov.l   r0,@(16,r7)
    sts     macl,r0
    mov.l   r0,@(20,r7)

    mov.l   .Lreport2,r7
    mov.l   .Lbss2,r4
    mov.l   .Lbss_words2,r5
    mov     #0,r6
.Lscan_bss:
    mov.l   @r4+,r0
    tst     r0,r0
    bt      .Lbss_zero
    add     #1,r6
.Lbss_zero:
    dt      r5
    bf      .Lscan_bss
    mov.l   r6,@(44,r7)
    mov.l   .Lvdp2,r4
    mov.l   .Lvdp_words2,r5
    mov     #0,r6
.Lscan_vdp:
    mov.l   @r4+,r0
    tst     r0,r0
    bt      .Lvdp_zero
    add     #1,r6
.Lvdp_zero:
    dt      r5
    bf      .Lscan_vdp
    mov.l   r6,@(48,r7)

    mov.l   .Lbios,r4
    mov.l   .Lbios_bytes,r5
    bsr     .Lfnv
    nop
    mov.l   r0,@(36,r7)
    mov.l   .Lprogram2,r4
    mov.l   .Lprogram_bytes,r5
    bsr     .Lfnv
    nop
    mov.l   r0,@(40,r7)

! Four independently checkable conditions. Exact call-state is also captured.
    mov     #0,r6
    mov.l   @(32,r7),r0
    mov.l   @(36,r7),r1
    cmp/eq  r1,r0
    bf      .Lcheck_bss
    add     #1,r6
.Lcheck_bss:
    mov.l   @(44,r7),r0
    tst     r0,r0
    bf      .Lcheck_vdp
    add     #2,r6
.Lcheck_vdp:
    mov.l   @(48,r7),r0
    tst     r0,r0
    bf      .Lcheck_image
    add     #4,r6
.Lcheck_image:
    mov.l   @(20,r7),r0
    mov.l   @(40,r7),r1
    cmp/eq  r1,r0
    bf      .Lchecks_done
    add     #8,r6
.Lchecks_done:
    mov.l   r6,@(52,r7)
    mov     #6,r0
    mov.l   r0,@(8,r7)
    bra     twc_terminal_loop
    nop

! R4=input,R5=nonzero length ->R0=FNV1a32; clobbersR1/R2/MACL.
.Lfnv:
    mov.l   .Lfnv_basis,r0
    mov.l   .Lfnv_prime,r1
.Lfnv_loop:
    mov.b   @r4+,r2
    extu.b  r2,r2
    xor     r2,r0
    mul.l   r1,r0
    sts     macl,r0
    dt      r5
    bf      .Lfnv_loop
    rts
    nop
    .align 2
.Lregs:             .long 0x002f1080
.Lreport2:          .long 0x002f1000
.Lbss2:             .long 0x060764d0
.Lbss_words2:       .long 0x000226cc
.Lvdp2:             .long 0x05c00000
.Lvdp_words2:       .long 0x00030000
.Lbios:             .long 0x26000000
.Lbios_bytes:       .long 0x00004000
.Lprogram2:         .long 0x06004000
.Lprogram_bytes:    .long 0x000724d0
.Lfnv_basis:        .long 0x811c9dc5
.Lfnv_prime:        .long 0x01000193

    .org 0x500
twc_terminal_loop:
    bra     twc_terminal_loop
    nop
