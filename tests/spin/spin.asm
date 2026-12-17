; CPU-bound PRL for the two 0000h-based user banks. No system
; calls inside the workload. Publish progress in the private DMA.
        org     0
base    equ     $
        org     100h
bdos    equ     base+5
        lxi     d,banner
        mvi     c,9
        call    bdos
        lxi     h,0
        lxi     b,0
        lxi     d,0a55ah
; Each outer pass is 65536 increments. Check register pairs and
; the foreground carry flag across interrupts.
again:  stc
inner:  inx     h
        shld    base+80h
        jnc     fail
        mov     a,h
        ora     l
        jnz     again
        mov     a,d
        cpi     0a5h
        jnz     fail
        mov     a,e
        cpi     05ah
        jnz     fail
        inx     b
        mov     a,c
        sta     base+82h
        cpi     100
        jnz     again
        mov     a,b
        ora     a
        jnz     fail
        lxi     d,done
        jmp     report
fail:   lxi     d,bad
report: mvi     c,9
        call    bdos
        jmp     base
banner: db      'SPIN running',13,10,'$'
done:   db      'SPIN complete',13,10,'$'
bad:    db      'SPIN damaged',13,10,'$'
        end
