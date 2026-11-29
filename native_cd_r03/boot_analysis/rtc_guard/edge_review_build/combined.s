	.file	"twc_start_edges.c"
	.text
	.text
	.section	.text.twc_start_edges_latch,"ax",@progbits
	.align 1
	.global	_twc_start_edges_latch
	.type	_twc_start_edges_latch, @function
_twc_start_edges_latch:
	mov.l	.L2,r1
	mov.b	@r1,r0
	mov.l	.L3,r1
	and	#48,r0
	mov.l	@r1,r2
	or	r2,r0
	mov.l	r0,@r1
	rts
	nop
.L4:
	.align 2
.L2:
	.long	100679213
.L3:
	.long	_twc_pending_start_edges
	.size	_twc_start_edges_latch, .-_twc_start_edges_latch
	.section	.text.twc_start_edges_consume,"ax",@progbits
	.align 1
	.global	_twc_start_edges_consume
	.type	_twc_start_edges_consume, @function
_twc_start_edges_consume:
! 22 "/workspace/scratch/9ccfcf27ee46/native_cd_r03/boot_analysis/input_injection/edge_retention/twc_start_edges.c" 1
	stc sr,r5
	mov r5,r0
	or #0xf0,r0
	ldc r0,sr
! 0 "" 2
	mov.l	.L6,r7
	mov.l	.L7,r6
	mov.l	@r7,r2
	mov.l	@r6,r3
	mov	r2,r0
	and	#16,r0
	shll16	r0
	shlr	r0
	shll8	r0
	mov	r0,r1
	mov	r2,r0
	and	#32,r0
	shll8	r0
	shlr2	r0
	or	r0,r1
	mov.l	.L8,r0
	and	r0,r3
	or	r3,r1
	mov.l	r1,@r6
	mov	#0,r1
	mov.l	r1,@r7
! 27 "/workspace/scratch/9ccfcf27ee46/native_cd_r03/boot_analysis/input_injection/edge_retention/twc_start_edges.c" 1
	ldc r5,sr
! 0 "" 2
	rts
	nop
.L9:
	.align 2
.L6:
	.long	_twc_pending_start_edges
.L7:
	.long	101154668
.L8:
	.long	-134219777
	.size	_twc_start_edges_consume, .-_twc_start_edges_consume
	.ident	"GCC: (GNU) 8.2.0"

    ! Append to compiler-generated assembly, then assemble as one unit.
    ! Keeping this branch in the consumer's section fixes its 12-bit reach.
    .section .text.twc_start_edges_consume,"ax"
    .align 1
    .global _twc_start_edges_tail
    .type _twc_start_edges_tail,@function
_twc_start_edges_tail:
    ! Original 043e4 has already popped R8-R10.  Finish its epilogue.
    mov.l @r15+,r11
    mov.l @r15+,r12
    mov.l @r15+,r13
    mov.l @r15+,r14
    ! The original call's PR is intact.  The C leaf returns to that caller.
    bra _twc_start_edges_consume
    nop
    .size _twc_start_edges_tail,.-_twc_start_edges_tail
