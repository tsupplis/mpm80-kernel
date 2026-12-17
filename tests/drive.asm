; Interactive COM fixture for two live callers in tests/dual.py.
; Keep the same process descriptor across requests.
        org     100h
bdos    equ     5
        lxi     h,0ab12h        ; identify this caller's bank to the monitor
        shld    805h
next:   lxi     d,ready
        mvi     c,9
        call    bdos
        mvi     c,1
        call    bdos
        cpi     'q'
        jz      0
        cpi     'x'
        jz      packet
        lxi     d,5ch           ; B:SECOND.TXT from the command line
        mvi     c,15
        cpi     'o'
        jz      fileop
        mvi     c,16
        cpi     'c'
        jz      fileop
        mvi     c,51
        lxi     d,1             ; reserve B
        cpi     'r'
        jz      issue
        mvi     d,1             ; release B
        cpi     'u'
        jz      issue
        lxi     d,16            ; out of range
        cpi     'i'
        jz      issue
        mvi     c,38
        lxi     d,2             ; shared access B
        cpi     'a'
        jz      issue
        inr     e               ; shared access A+B
        cpi     'm'
        jz      issue
        mvi     c,39
        lxi     d,2             ; free B
        cpi     'f'
        jnz     next
fileop: call    bdos
        cpi     0ffh
        jz      result
        xra     a               ; directory slot 0..3 means success
        jmp     result
issue:  call    bdos
result: ora     a
        lxi     d,ok
        jz      report
        cpi     0ffh
        lxi     d,denied
        jnz     next
report: mvi     c,9
        call    bdos
        jmp     next
; The monitor supplies a DMA address and a BDOS 51 request in this TPA.
packet: lhld    800h
        xchg
        mvi     c,26
        call    bdos
        lhld    802h
        xchg
        mvi     c,51
        call    bdos
        sta     804h            ; publish result only on return
        jmp     next
ready:  db      13,10,'Drive test>$'
ok:     db      ' OK$'
denied: db      ' Denied$'
        end
