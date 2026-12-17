; PL/M-80 passes function in C and argument in DE. BDOS returns a byte in A.
; The PRL entry jumps to the compiler-generated LXI SP before pstart.
        name    x0100
        public  mon1,mon2,mon3,maxb,fcb
        extrn   pstart
        cseg
        jmp     pstart-3
offset	equ	0000h
mon1    equ     0005h+offset
mon2    equ     0005h+offset
mon3    equ     0005h+offset
maxb    equ     0006h+offset
fcb     equ     005ch+offset
        end
