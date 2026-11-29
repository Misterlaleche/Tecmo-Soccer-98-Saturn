	.file	"twc_retail_handoff.c"
	.text
	.text
	.align 1
	.type	_wait_smpc, @function
_wait_smpc:
	mov.l	.L8,r1
	mov.l	.L9,r3
	mov	r1,r2
.L3:
	mov.b	@r3,r0
	tst	#1,r0
	bt.s	.L11
	tst	r1,r1
	dt	r2
	bf.s	.L3
	add	#-1,r1
	tst	r1,r1
.L11:
	mov	#-1,r0
	rts	
	negc	r0,r0
.L10:
	.align 2
.L8:
	.long	16777216
.L9:
	.long	537919587
	.size	_wait_smpc, .-_wait_smpc
	.align 1
	.global	_twc_retail_handoff_reset
	.type	_twc_retail_handoff_reset, @function
_twc_retail_handoff_reset:
	mov.l	r8,@-r15
	mov.l	r9,@-r15
	mov.w	.L42,r1
	sts.l	pr,@-r15
! 46 "twc_retail_handoff.c" 1
	ldc r1,sr
! 0 "" 2
	mov.w	.L43,r1
	mov	#16,r2
	mov.b	r2,@r1
! 48 "twc_retail_handoff.c" 1
	nop
	nop
	nop
	nop
! 0 "" 2
	mov.l	.L44,r1
	mov.l	@r1,r2
	mov.l	.L45,r1
	cmp/eq	r1,r2
	bf	.L106
	mov.l	.L46,r1
	mov.l	@r1,r2
	mov.l	.L47,r1
	cmp/eq	r1,r2
	bf	.L106
	mov.l	.L48,r1
	mov.l	.L49,r2
	mov.l	@r1,r1
	cmp/eq	r2,r1
	bf	.L106
	mov.l	.L50,r2
	mov.l	@r2,r2
	cmp/eq	r1,r2
	bf	.L106
	mov.l	.L51,r1
	mov.l	@r1,r2
	mov.l	.L52,r1
	cmp/eq	r1,r2
	bf	.L106
	mov.l	.L53,r1
	mov.l	@r1,r2
	mov.l	.L54,r1
	cmp/eq	r1,r2
	bf	.L106
	mov.l	.L55,r1
	mov.l	@r1,r2
	mov.l	.L56,r1
	cmp/eq	r1,r2
	bt	.L107
.L106:
	bra	.L33
	nop
.L107:
	mov.l	.L57,r2
	mov	#-65,r3
	mov.l	.L58,r8
	mov.l	@r2,r1
	and	r3,r1
	mov.l	r1,@r2
	jsr	@r8
	nop
	tst	r0,r0
	bf	.L14
.L15:
	mov.l	.L59,r0
.L12:
	lds.l	@r15+,pr
	mov.l	@r15+,r9
	rts	
	mov.l	@r15+,r8
	.align 1
.L42:
	.short	240
.L43:
	.short	-366
.L60:
	.align 2
.L44:
	.long	536870912
.L45:
	.long	536871424
.L46:
	.long	536870916
.L47:
	.long	100671488
.L48:
	.long	536872448
.L49:
	.long	100665674
.L50:
	.long	536873472
.L51:
	.long	637534848
.L52:
	.long	100665360
.L53:
	.long	637534976
.L54:
	.long	100665236
.L55:
	.long	637535040
.L56:
	.long	100665264
.L57:
	.long	637550372
.L58:
	.long	_wait_smpc
.L59:
	.long	403458
.L14:
	mov.l	.L61,r1
	mov	#1,r2
	mov.b	r2,@r1
	add	#-68,r1
	mov	#7,r2
	mov.b	r2,@r1
	jsr	@r8
	nop
	tst	r0,r0
	bt	.L15
	mov.l	.L62,r1
	mov.b	@r1,r0
	cmp/eq	#7,r0
	bf	.L15
	mov.l	.L63,r1
	mov	#-1,r2
	mov	#-2,r3
	mov.b	@r1,r0
	or	#16,r0
	mov.b	r0,@r1
	mov.l	.L64,r1
	mov.l	r2,@r1
	mov	#-80,r2
	mov.l	@r2,r1
	and	r3,r1
	mov.l	r1,@r2
	mov	#0,r3
	mov.l	.L65,r1
	mov	#6,r2
.L16:
	mov.l	r3,@r1
	dt	r2
	bf.s	.L16
	add	#4,r1
	mov	#7,r2
	mov.l	r2,@r1
	mov	#0,r3
	mov.l	.L66,r1
	mov	#6,r2
.L17:
	mov.l	r3,@r1
	dt	r2
	bf.s	.L17
	add	#4,r1
	mov	#7,r2
	mov.l	r2,@r1
	mov	#6,r3
	mov.l	.L67,r2
	mov	#0,r1
.L18:
	mov.l	r1,@r2
	dt	r3
	bf.s	.L18
	add	#4,r2
	mov	#7,r3
	mov.l	r3,@r2
	mov.l	.L68,r2
	mov.l	.L69,r3
	mov.l	r1,@r2
	mov.l	r1,@(32,r2)
	mov.l	.L70,r2
	mov.l	r2,@r3
	mov.l	r2,@(4,r3)
	mov	#31,r3
	mov.l	.L71,r2
	mov.l	r3,@r2
	add	#-40,r2
	mov.w	.L72,r3
	mov.l	r3,@r2
	mov.w	.L73,r3
	mov.l	r3,@(4,r2)
	mov.l	r1,@(8,r2)
	mov.l	.L74,r1
	mov.w	.L78,r2
	dt	r2
.L108:
	mov.l	.L79,r3
	bf.s	.L20
	add	r1,r3
	mov.l	.L77,r1
	mov.w	.L78,r2
	dt	r2
.L109:
	mov.l	.L79,r3
	bf.s	.L22
	add	r1,r3
	mov.l	.L80,r1
! 81 "twc_retail_handoff.c" 1
	ldc r1,vbr
! 0 "" 2
	mov.l	.L81,r1
	mov	#64,r8
	mov.l	@r1,r9
.L23:
	mov	r8,r4
	mov	#0,r5
	jsr	@r9
	add	#1,r8
	mov	r8,r0
	cmp/eq	#96,r0
	bf	.L23
	mov.l	.L82,r1
	mov.l	.L83,r4
	mov.l	@r1,r1
	jsr	@r1
	nop
	mov.w	.L84,r1
	mov	#1,r2
	mov.w	r2,@r1
	add	#2,r1
	mov	#0,r2
	mov.w	r2,@r1
	mov.w	.L85,r1
	mov.w	.L86,r2
	mov.w	r2,@r1
	add	#2,r1
	mov.w	.L87,r2
	mov.w	r2,@r1
	add	#2,r1
	mov.w	.L88,r2
	mov.w	r2,@r1
	add	#2,r1
	mov.w	.L89,r2
	mov.w	r2,@r1
	add	#2,r1
	mov.w	.L90,r2
	mov.w	r2,@r1
	add	#124,r1
	mov.w	.L91,r2
	mov.w	r2,@r1
	mov	#-88,r1
	mov	#108,r2
	mov.l	r2,@r1
	mov	#-96,r1
	mov	#109,r2
	mov.l	r2,@r1
	mov	#110,r2
	mov.w	.L92,r1
	mov.l	r2,@r1
	mov	#-127,r2
	mov.w	.L93,r1
	mov.b	r2,@r1
	mov	#16,r2
	mov.w	.L94,r1
	mov.b	r2,@r1
! 104 "twc_retail_handoff.c" 1
	nop
	nop
	nop
	nop
! 0 "" 2
	mov	#1,r2
	mov.b	r2,@r1
	mov.l	.L95,r1
	mov.w	.L96,r2
	add	#-8,r1
	mov.l	@(8,r1),r4
	mov.l	@r1,r1
	and	r2,r4
	mov.w	.L97,r2
	jsr	@r1
	or	r2,r4
	mov.l	.L103,r1
	mov.w	@r1,r1
	cmp/pz	r1
	bt.s	.L24
	extu.w	r1,r7
	mov.l	.L99,r2
	mov.l	.L100,r1
.L26:
	mov.w	@r2,r0
	tst	#8,r0
	bf.s	.L25
	mov	r7,r0
	dt	r1
	bf	.L26
	mov.l	.L101,r0
	bra	.L12
	nop
.L20:
	mov.l	@r1+,r7
	mov.l	r7,@r3
	bra	.L108
	dt	r2
.L22:
	mov.l	@r1+,r7
	mov.l	r7,@r3
	bra	.L109
	dt	r2
.L33:
	mov.l	.L102,r0
	bra	.L12
	nop
.L25:
	mov.l	.L103,r1
	and	#1,r0
	mov.w	r0,@r1
.L24:
	mov	#0,r2
	mov.w	.L104,r1
! 119 "twc_retail_handoff.c" 1
	ldc r1,gbr
	ldc r2,sr
! 0 "" 2
	bra	.L12
	mov	#0,r0
	.align 1
.L72:
	.short	1023
.L73:
	.short	511
.L78:
	.short	129
.L84:
	.short	-288
.L85:
	.short	-416
.L86:
	.short	256
.L87:
	.short	24673
.L88:
	.short	25187
.L89:
	.short	25701
.L90:
	.short	26112
.L91:
	.short	26729
.L92:
	.short	-244
.L93:
	.short	-496
.L94:
	.short	-366
.L96:
	.short	-32768
.L97:
	.short	32766
.L104:
	.short	-512
.L105:
	.align 2
.L61:
	.long	537919587
.L62:
	.long	537919583
.L63:
	.long	637549915
.L64:
	.long	637403296
.L65:
	.long	637403136
.L66:
	.long	637403168
.L67:
	.long	637403200
.L68:
	.long	637403232
.L69:
	.long	637403312
.L70:
	.long	535830512
.L71:
	.long	637403320
.L74:
	.long	536872448
.L79:
	.long	100661760
.L77:
	.long	536873472
.L80:
	.long	100663296
.L81:
	.long	637534976
.L82:
	.long	637534848
.L83:
	.long	536875136
.L95:
	.long	637535048
.L103:
	.long	637009920
.L99:
	.long	637009924
.L100:
	.long	16777216
.L101:
	.long	403459
.L102:
	.long	403457
	.size	_twc_retail_handoff_reset, .-_twc_retail_handoff_reset
	.ident	"GCC: (GNU) 8.2.0"
