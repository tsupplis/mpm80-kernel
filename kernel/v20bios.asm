	title 'MP/M-80 IBM PC BIOS'
	maclib map80
	org	biobase
; XIOS owns both boot entries and installs the restart at page zero.
	jmp	0
	jmp	0
	jmp	status
	jmp	conin
	jmp	conout
	jmp	conout	; list echoes to console
	jmp	conout	; punch echoes to console
	jmp	conin	; reader uses console
	jmp	home
	jmp	select
	jmp	settrk
	jmp	setsec
	jmp	setdma
	jmp	read
	jmp	write
	jmp	listst
	jmp	sectran

native:	db	0edh,0edh,82h	; NEC CALLN 82h
	ret

status:	mvi	a,2
	jmp	native
conin:	mvi	a,3
	jmp	native
conout:	mvi	a,4
	jmp	native
listst:	mvi	a,0ffh
	ret
home:	lxi	b,0
settrk:	mvi	a,10
	jmp	native
setsec:	mvi	a,11
	jmp	native
setdma:	mvi	a,12
	jmp	native
read:	mvi	a,13
	jmp	native
write:	mvi	a,14
	jmp	native

; Per-drive DPH scratch and allocation vectors belong to BDOS. Disk
; buffers may be shared. Native SELDSK supplies the label DPB for HDs;
; removable 320K drives use independent changed-media checksum vectors.
select:	mov	b,e	; BDOS login flag, bit 0 set on subsequent selects
	lxi	h,flpdpb
	lxi	d,hddpb
	mvi	a,9
	call	native
	lxi	h,0
	ora	a
	rz
	dcr	a
	jz	flpdph
	dcr	a
	lxi	h,hddph
	jmp	dphofs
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
	end
