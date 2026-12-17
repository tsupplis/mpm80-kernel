; MP/M II. Resident PC CBIOS in F800-FFFF.
	maclib map80
	org dualbas
	jmp vectors
	jmp warm
	jmp biobase+6
	jmp getkey
	jmp biobase+12
	jmp noop
	jmp noop
	jmp getkey
	jmp biobase+24
	jmp biobase+27
	jmp biobase+30
	jmp biobase+33
	jmp biobase+36
	jmp rdrec
	jmp wrrec
	jmp biobase+45
	jmp biobase+48
; Memory selection and device polling. The PC timer slices user code.
	jmp selmem
	jmp poll
	jmp startclk
	jmp stopclk
	jmp exitreg
	jmp maxcon
	jmp init
	jmp slice

; GENSYS patches the four links and system data pointer after WBOOT.
vectors: jmp warm
usersel: jmp 0
syssel:  jmp 0
pdisp:   jmp 0
xdos:	jmp 0
	dw 0
warm:	mvi c,0
	jmp xdos
maxcon:	mvi a,2
	ret
; SYSTEMINIT receives the direct warm boot entry in HL.
init:	mvi a,0c3h
	sta 0
	shld 1
	mvi a,16	; copy the warm-boot vector to both user banks
	db 0edh,0edh,82h
	ret
exitreg:	ei
noop:	ret

; D holds the caller's console. Yield through XDOS poll device while
; waiting so the other TMP or its application can run.
getkey:	call biobase+6
	ora a
	jnz fetch
	push d
	mov e,d
	mvi d,0
	mvi c,131
	call xdos
	pop d
	jmp getkey
fetch:	call biobase+9
	ora a
	jz getkey
	ret
poll:	mov d,c
	jmp biobase+6

; BC points at the four-byte MP/M memory descriptor. Byte 3 is the bank.
selmem:	inx b
	inx b
	inx b
	ldax b
	mov c,a
	mvi a,15
native:	db 0edh,0edh,82h	; NEC CALLN 82h
	ret

; BDOS runs in bank zero. Use the GENSYS links to select the calling
; process for the DMA transfer and return to BDOS with its result in A.
rdrec:	call usersel
	call biobase+39
	jmp finish
wrrec:	call usersel
	call biobase+42
finish:	push psw
	call syssel
	pop psw
	ret

startclk: mvi a,17
	jmp native
stopclk: mvi a,18
	jmp native

; Idle, an interrupted user or a completed console write enters via
; XIDLE with a return address on the 8080 stack. Poll for key changes,
; then set XDOS flags on a private stack in the last 20 bytes of XIOS.
; Function 133 does not dispatch. Restore all registers before PDISP.
slice:	push psw
	call biobase+6
signal:	di
	mvi a,19
	call native
	ora a
	jz resume
	push psw
	push h
	lxi h,0
	dad sp
	lxi sp,dualbas+100h
	push h
	push b
	push d
	mov e,a
	mvi c,133
	call xdos
	pop d
	pop b
	pop h
	sphl
	pop h
	pop psw
	dcr a		; after a second, check for a simultaneous delay tick
	jnz signal
resume:	pop psw
	jmp pdisp
	end
