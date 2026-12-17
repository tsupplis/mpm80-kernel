	title	'MP/M II V2.0 Abort Resident System Process'
	name	'abort'
	cseg
;abort:
;do;

;$include (copyrt.lit)
;/*
;  Copyright (C) 1979, 1980, 1981
;  Digital Research
;  P.O. Box 579
;  Pacific Grove, CA 93950
;
;  Revised:
;    14 Sept 81  by Thomas Rolander
;*/
;$include (common.lit)
;$nolist
;$include (proces.lit)
;$nolist
;$include (queue.lit)
;$nolist
;$include (mon2.lit)
;$nolist
;$include (datapg.ext)
;$nolist
;$include (mon2.ext)
;$nolist
;$include (bdos.ext)
;$nolist

;  declare rlrpd based rlr process$descriptor;

;/*
;  Abort Process Data Segment
;*/
;  declare os address;
os:	dw	$-$

;  declare abort$pd process$descriptor
;    initial (0,rtr$status,20,.abort$entrypt,
;             'ABORT  ',' '+80h,0,0ffh,0);
abortpd:
	dw	0	; pl
	db	0	; status
	db	20	; priority
	dw	abortentrypt	; stkptr
	db	'ABORT  ',' '+80h ; name
	db	$-$	; console
	db	0ffh	; memseg (system)
	dw	$-$	; b
	dw	$-$	; thread
	dw	$-$	; disk set DMA
	db	$-$	; disk select / user code
	dw	$-$	; dcnt
	db	$-$	; searchl
	dw	$-$	; searcha
	dw	$-$	; drvact
	ds	20	; registers
	ds	2	; scratch

apcb:
abtpd:	dw	0
abortmsg:
param:
dskslct: ds	1
console: ds	1
pname:	ds	8
abtcns:	ds	1
	ds	2	;digit and terminator after an eight-character name
msglen	equ	$-abortmsg


; The stack includes the initial PC. No parser pushes or subroutine calls.
abortstk:
	dw	0c7c7h,0c7c7h,0c7c7h,0c7c7h
	dw	0c7c7h,0c7c7h,0c7c7h,0c7c7h
	dw	0c7c7h,0c7c7h
abortentrypt:
	dw	abort

abortuqcb:
	dw	abortlqcb
	dw	abortmsg

abortlqcb:
	dw	$-$	; ql
	db	'ABORT   '	; name
	dw	msglen
	dw	1	; nmbmsgs
	dw	$-$	; dqph
	dw	$-$	; nqph
	dw	$-$	; mh
	dw	$-$	; mt
	dw	$-$	; bh
	ds	2	; link
; The last five queue bytes hold the one-time MAKEQ setup until the
; first message arrives. Keep the resident process within one page.
	ds	msglen-5
abort:
	lxi	d,abortlqcb
	mvi	c,86h
;      do forever;
@4:
	CALL	MON1
;        call mon1 (read$queue,.abort$uqcb);
	LXI	D,ABORTUQCB
	MVI	C,89H
	CALL	MON1
; The high nibble selects the printer. Default to the caller's console.
	lxi	h,console
	mov	a,m
	sta	abortpd+0eh
	ani	0fh
	mov	b,a
	mvi	c,9		; eight name bytes plus delimiter
nextch:
	inx	h
	mov	a,m
	cpi	' '
	jc	padname
	jz	number
	dcr	c
	jnz	nextch
	jmp	failed		; overlong name
number:
	inx	h
	mov	a,m
	sui	'0'
	cpi	10
	jnc	failed
	mov	b,a
	inx	h
	mov	a,m
	dcx	h
	dcx	h
	cpi	' '+1		; never treat 10 as console 1
	jnc	failed
padname:
	mvi	m,' '
	inx	h
	dcr	c
	jnz	padname
	dcx	h
	mov	m,b		; abtcns
;        /* parameters to MON2 abort process are terminate
;           system or non-sytem process & release memory segment */
;	apcb.param = 00ffh;
	lxi	h,00ffh
	shld	param
;        if mon2 (abort$process,.apcb) = 255 then
	LXI	D,apcb
	MVI	C,9dH
	CALL	MON2
	mov	a,l
	cpi	0ffh
failed:			; carry clear on parse failure or XDOS error
	mvi	c,9
	lxi	d,abortfail
	cnc	mon1
@9:
;        call mon1 (detlst,0);
	mvi	c,9fh
	call	mon1
;        call mon1 (detach,0);
	MVI	C,93H
;      end; /* forever */
	JMP	@4
;    end abort;

;  mon1:
mon1:
;    procedure (func,info) external;
;      declare func byte;
;      declare info address;
;    end mon1;

;  mon2:
mon2:
;    procedure (func,info) byte external;
;      declare func byte;
;      declare info address;
;    end mon2;

	lhld	os
	pchl

abortfail:
	db	'Abort failed.$'

;end abort;
	END
