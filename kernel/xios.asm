; MP/M II. Resident PC CBIOS in F800-FFFF.
	maclib map80
	maclib svc80
	org xiostb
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
	jmp biosini
	if $ ne slicept
	dw BADVEC
	endif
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
	mvi a,nbank
native:	db 0edh,0edh,natint	; NEC CALLN 82h
	ret

; A holds the caller's DMA bank. Only a declined transfer (Z) needs
; the GENSYS selectors. A completed disk error must not be retried here.
rdrec:	call tryrd
	rnz
	call usersel
	call biobase+39
	jmp finish
wrrec:	call trywr
	rnz
	call usersel
	call biobase+42
finish:	push psw
	call syssel
	pop psw
	ret

startclk: mvi a,nstart
	jmp native
stopclk: mvi a,nstop
	jmp native

; Idle, an interrupted user or a completed console write enters via
; XIDLE with a return address on the 8080 stack. Poll for key changes,
; then set XDOS flags on a private stack in the last 20 bytes of XIOS.
; Function 133 does not dispatch. Restore all registers before PDISP.
slice:	push psw
	call biobase+6
signal:	di
	mvi a,nflag
	call native
	ora a
	jz resume
	push psw
	push h
	lxi h,0
	dad sp
	lxi sp,xiostb+100h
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

; Private code gates. Leave the final 20 bytes for the flag stack.
	if $ gt sysin
	dw BADGATE
	endif
	org sysin
	jmp codein
	jmp codeout
	end
