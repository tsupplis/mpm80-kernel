        title   'DFORM - MP/M-80 floppy formatter'
        org     0
base    equ     $
bdos    equ     base+5
tail    equ     base+80h
cr      equ     13
lf      equ     10
        org     100h

; Parse the counted tail. Never infer a drive or ignore trailing text.
        lxi     h,0
        dad     sp
        shld    entrysp
        lxi     h,tail
        mov     b,m
        inx     h
        call    spaces
        jz      usage
        mov     a,m
        ani     5fh
        cpi     'A'
        jc      usage
        cpi     'C'
        jnc     usage
        sta     letter
        sui     'A'
        sta     drive
        call    step
        jz      usage
        mov     a,m
        cpi     ':'
        jnz     usage
        call    step
group:  call    spaces
        jz      ask
        mov     a,m
        cpi     '['
        jnz     usage
        call    step
        jz      usage
option: mov     a,m
        ani     5fh
        cpi     'V'
        jz      mode
        cpi     'Q'
        jz      mode
        lda     sized
        ora     a
        jnz     usage
        inr     a
        sta     sized
        mov     a,m
        lxi     d,k320
        cpi     '3'
        jz      digit
        lxi     d,k720
        cpi     '7'
        jz      digit
        lxi     d,k1440
        cpi     '1'
        jnz     usage
digit:  ldax    d
        inx     d
        cpi     '$'
        jz      config
        mov     c,a
        mov     a,b
        ora     a
        jz      usage
        mov     a,c
        cmp     m
        jnz     usage
        call    step
        jmp     digit

; Each profile ends with the service prefix, cylinders, sectors per
; head and two boot-sector marker bytes.
config: push    h
        lxi     h,profile
        mvi     c,5
copycfg:ldax    d
        mov     m,a
        inx     d
        inx     h
        dcr     c
        jnz     copycfg
        pop     h
        jmp     more
mode:   mov     c,a
        lda     verify
        ora     a
        jnz     usage
        mov     a,c
        sta     verify
        call    step
more:   mov     a,b
        ora     a
        jz      ask
        mov     a,m
        cpi     ']'
        jnz     option
        call    step
        jmp     group
step:   inx     h
        dcr     b
        ret
spaces: mov     a,b
        ora     a
        rz
        mov     a,m
        cpi     ' '
        jz      blank
        cpi     9
        rnz
blank:  call    step
        jmp     spaces

usage:  lxi     d,help
        jmp     print
ask:    lhld    marker
        shld    image+510
        lxi     d,erase
        call    print
        lda     profile
        lxi     d,k320
        cpi     40h
        jz      size
        lxi     d,k720
        cpi     50h
        jz      size
        lxi     d,k1440
size:   call    print
        lxi     d,prompt
        call    print
        mvi     c,1
        call    bdos
        ani     5fh
        cpi     'Y'
        lxi     d,cancel
        jnz     print

; Only hold the drive while working. A failed reservation never releases
; another process's claim. MP/M also cleans up if ABORT ends this PRL.
        xra     a
        call    maint
        lxi     d,busy
        jnz     print
        lxi     d,packet
        mvi     c,26
        call    bdos
        lxi     d,fmtmsg
        call    print
fmt:    mvi     a,5
        call    io
        call    advance
        jnz     fmt

; The loader occupies the same eight system sectors on every profile.
        lxi     d,wrmsg
        call    print
        lxi     h,image
write:  push    h
        lxi     d,buffer
        lxi     b,512
move:   mov     a,m
        stax    d
        inx     h
        inx     d
        dcx     b
        mov     a,b
        ora     c
        jnz     move
        mvi     a,3
        call    io
        pop     h
        lxi     d,512
        dad     d
        call    incsec
        cpi     9
        jnz     write
        lda     verify
        cpi     'Q'
        lxi     d,skipped
        jz      finish

; Compare the first eight sectors to the installed track, including its
; geometry marker. Every other byte must have the format fill value.
        lxi     d,vermsg
        call    print
        lxi     h,image
        shld    expect
        mvi     a,1
        sta     sector
read:   mvi     a,2
        call    io
        lxi     d,buffer
        lxi     b,512
        lhld    expect
        mov     a,h
        ora     l
        jz      filled
compare:ldax    d
        cmp     m
        jnz     differ
        inx     h
        inx     d
        dcx     b
        mov     a,b
        ora     c
        jnz     compare
        shld    expect
        lda     sector
        cpi     8
        jnz     next
        lxi     h,0
        shld    expect
        jmp     next
filled: ldax    d
        cpi     0e5h
        jnz     differ
        inx     d
        dcr     c
        jnz     filled
        dcr     b
        jnz     filled
next:   call    incsec
        dcr     a
        lxi     h,spt
        cmp     m
        jc      read
        call    advance
        jnz     read
        lxi     d,success
        jmp     finish

incsec: lda     sector
        inr     a
        sta     sector
        ret

; Visit the two heads of each cylinder. Wrap to 0/0/1 on completion.
advance:mvi     a,1
        sta     sector
        lda     head
        xri     1
        sta     head
        rnz
        lxi     h,cyl
        inr     m
        lda     cyls
        cmp     m
        rnz
        mvi     m,0
        ret

; Poll between transfers. Restore the original PRL stack on every
; error exit, including a cancellation in the boot-track loop.
io:     lxi     h,profile
        ora     m
        sta     opcode
        mvi     a,3
        sta     tries
retry:  mvi     c,6
        mvi     e,0ffh
        call    bdos
        cpi     3
        lxi     d,stopped
        jz      abort
        lda     opcode
        call    maint
        rz
        cpi     0ffh
        lxi     d,protect
        jz      abort
        lxi     h,tries
        dcr     m
        jnz     retry
        lxi     d,failed
        jmp     abort
differ: lxi     d,badread
abort:  lhld    entrysp
        sphl
finish: push    d
        lxi     d,tail
        mvi     c,26
        call    bdos
        mvi     a,1
        call    maint
        pop     d
        jz      print
        lxi     d,relerr
print:  mvi     c,9
        jmp     bdos

; Private BDOS 51. The kernel alone maps the logical drive to a unit.
maint:  mov     d,a
        lda     drive
        mov     e,a
        mvi     c,51
        call    bdos
        ora     a
        ret

help:   db      cr,lf,'MP/M-80 FLOPPY FORMATTER VER 1.0N',cr,lf
        db      'USAGE: DFORM drive: { [options] ... }',cr,lf,cr,lf
        db      '  A: or B:  Target floppy drive (required)',cr,lf
        db      '  320       Double-sided, 320K (default)',cr,lf
        db      '  720/1440  Double-sided, 720K or 1440K',cr,lf
        db      '  V         Verify after formatting (default)',cr,lf
        db      '  Q         Quick format: skip verification',cr,lf
        db      '  Combine options: [720V] or [720] [V; closing ] is optional.',cr,lf
        db      '  Examples: DFORM A:[720V]   DFORM B: [V',cr,lf,'$'
erase:  db      'Erase $'
prompt: db      'K floppy '
letter: db      'A: (Y/N)? $'
cancel: db      cr,lf,'Cancelled.',cr,lf,'$'
busy:   db      cr,lf,'Drive busy. No changes made.',cr,lf,'$'
fmtmsg: db      cr,lf,'Formatting...',cr,lf,'$'
wrmsg:  db      'Writing boot track...',cr,lf,'$'
vermsg: db      'Verifying...',cr,lf,'$'
success:db      'Format complete. Verified.',cr,lf,'$'
skipped:db      'Format complete. Verification skipped.',cr,lf,'$'
protect:db      'Refused. Boot drive or unsupported floppy.',cr,lf,'$'
stopped:db      'Cancelled. Disk may be partially formatted.',cr,lf,'$'
failed: db      'Disk I/O failed. Disk may be partially formatted.',cr,lf,'$'
badread:db      'Verification failed. Check the disk.',cr,lf,'$'
relerr: db      'Cannot release drive.',cr,lf,'$'

k720:   db      '720$',50h,80,9,1,72
k1440:  db      '1440$',60h,80,18,1,144
k320:   db      '320$'
profile:db      40h
cyls:   db      40
spt:    db      8
marker: db      0e5h,1
sized:  db      0
verify: db      0
drive:  ds      1
opcode: ds      1
tries:  ds      1
entrysp:ds      2
expect: ds      2
packet:
sector: db      1
cyl:    db      0
head:   db      0,0
buffer: ds      512
; The command build installs the local boot track before the PRL bitmap.
image:  ds      4095
        db      0
        end
