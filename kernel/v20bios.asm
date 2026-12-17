	title 'MP/M-80 IBM PC BIOS'
	maclib map80
	maclib svc80
	org	biobase
; XIOS owns both boot entries.
	jmp	0
	jmp	0
	jmp	status
	jmp	conin
	jmp	conout
	jmp	list
	jmp	punch
	jmp	reader
	jmp	home
	jmp	select
	jmp	settrk
	jmp	setsec
	jmp	setdma
	jmp	read
	jmp	write
	jmp	listst
	jmp	sectran

listst:	mvi	a,nlstst
native:	db	0edh,0edh,natint	; NEC CALLN 82h
	ret

status:	mvi	a,nstat
	jmp	native
conin:	mvi	a,nkey
	jmp	native
conout:	mvi	a,nputy
	jmp	native
list:	mvi	a,nlist
	jmp	native
home:	lxi	b,0
settrk:	mvi	a,ntrk
	jmp	native
setsec:	mvi	a,nsec
	jmp	native
setdma:	mvi	a,ndma
	jmp	native
read:	mvi	a,nread
	jmp	native
write:	mvi	a,nwrit
	jmp	native

; Per-drive DPH scratch and allocation vectors belong to BDOS. Disk
; buffers may be shared. Native SELDSK supplies the label DPB for HDs;
; removable 320K drives use independent changed-media checksum vectors.
select:	mov	b,e	; BDOS login flag, bit 0 set on subsequent selects
	lxi	h,flpdpb
	lxi	d,hddpb
	mvi	a,nsel
	call	native
	lxi	h,0
	ora	a
	rz
	dcr	a
	jz	flpdph
	; The two fixed DPHs immediately follow the four floppy DPHs.
	adi	(hddph-dph)/16-1
	mov	c,a
flpdph:	mov	a,c
	lxi	h,dph
dphofs:	rlc
	rlc
	rlc
	rlc
	mov	e,a
	mvi	d,0
	dad	d
	ret
sectran:	mov	h,b
	mov	l,c
	ret
dph:	dw	0,0,0,0,dirbuf,flpdpb,checkv,allocv
	dw	0,0,0,0,dirbuf,flpdpb+15,checkv+64,allocv+45
	dw	0,0,0,0,dirbuf,flpdpb+30,checkv+128,allocv+90
	dw	0,0,0,0,dirbuf,flpdpb+45,checkv+192,allocv+135
hddph:	dw	0,0,0,0,dirbuf,hddpb,0,hdalv
	dw	0,0,0,0,dirbuf,hddpb+15,0,hdalv+512
dirbuf:	ds	128
checkv:	ds	256	; four removable disks, max 256 directory entries each
allocv:	ds	180	; four vectors for up to 355 blocks each
flpdpb:	ds	60	; one 15-byte DPB per floppy
hddpb:	ds	30
hdalv:	ds	1024	; two vectors for up to 4096 blocks each

; The public BIOS table and the DPH layout stay fixed. These entries
; serve XIOS and TMP. Refuse to overlap either allocation vector.
	if	$ gt biosini
	dw	ALVOVER
	endif
	org	biosini
	jmp	init
	jmp	rdrec
	jmp	wrrec
	if	$ ne editln
	dw	BADVEC
	endif
	jmp	edit
	if	$ ne codein
	dw	BADGATE
	endif
	jmp	enter
	jmp	leave
	jmp	preempt
	jmp	maint
	jmp	startclk
	jmp	stopclk

maint:	mvi	a,nmaint
	jmp	native
startclk: mvi	a,nstart
	jmp	native
stopclk: mvi	a,nstop
	jmp	native

; SYSTEMINIT supplies the warm boot entry in HL and breakpoint RST in C.
init:	mvi	a,0c3h
	sta	0
	shld	1
	mvi	a,nwarm	; pass C through to initialize both banks
	jmp	native

; Pass the bank hint in B and our directory buffer address in HL.
; Return Z only for FFh (declined). Preserve BDE and the write type C.
rdrec:	push	b
	mov	b,a
	mvi	a,nget
	jmp	record
wrrec:	push	b
	mov	b,a
	mvi	a,nsend
record:	lxi	h,dirbuf
	call	native
	pop	b
	cpi	0ffh
	ret

; EDITLN consumes one key. TMP owns the line buffer and waits for input.
edit:	mvi	a,nedit
	jmp	native

; XBDOS takes C and DE. Only the outer call needs a return through
; LEAVE. Keep that continuation on the calling process's own stack.
enter:	mvi	a,nsys
	call	native
	ora	a
	rz
	pop	h
	push	d
	lxi	d,leave
	xchg
	xthl
	xchg
	pchl

; The application PC is already on its stack. Enter XIDLE in system
; code and restore the application's code segment when it is scheduled.
preempt: push	psw
	mvi	a,nsys
	call	native
	pop	psw
	call	slicept
leave:	push	psw
	mvi	a,napp
	call	native
	pop	psw
	ret

punch:	mvi	a,npunch
	jmp	native
reader:	mvi	a,nreader
	jmp	native
	end
