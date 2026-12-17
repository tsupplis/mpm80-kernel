        org     0
base    equ     $
        org     100h
        lxi     d,clear
        mvi     c,9             ; BDOS console string output
        jmp     base+5          ; return to MP/M
clear:  db      1bh,'E','$'
        end
