; Exercise XDOS function 141. Publish phase changes in the private
; command buffer so the monitor can time only the wait, outside disk I/O.
        org     0
base    equ     $
bdos    equ     base+5
phase   equ     base+80h
        org     100h
        mvi     a,1
        sta     phase
        lxi     d,36
        mvi     c,141
        call    bdos
        mvi     a,2
        sta     phase
        lxi     d,done
        mvi     c,9
        call    bdos
        mvi     c,0
        jmp     bdos
done:   db      'Delay complete',13,10,'$'
        end
