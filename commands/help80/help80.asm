        title   'MP/M-80 command help'
        org     0
base    equ     $
bdos    equ     base+5
tail    equ     base+80h
cr      equ     13
lf      equ     10
        org     100h

; Trim the counted CLI tail. Do not rely on an FCB truncated to 8.3.
        lxi     h,tail
        mov     c,m
        mvi     b,0
        dad     b
right:  mov     a,c
        ora     a
        jz      index
        mov     a,m
        cpi     ' '
        jnz     first
        dcx     h
        dcr     c
        jmp     right
first:  lxi     d,tail
left:   inx     d
        ldax    d
        cpi     ' '
        jnz     find
        dcr     c
        jmp     left

; Each string starts with the complete command name. The space before
; its arguments or the end of the syntax line delimits the lookup key.
find:   lxi     h,topics
next:   mov     a,m
        ora     a
        jz      unknown
        push    h
        push    d
        mov     b,c
match:  ldax    d
        cpi     ' '
        jz      skip
        cpi     'a'
        jc      compare
        cpi     'z'+1
        jnc     compare
        sui     20h
compare:cmp     m
        jnz     skip
        inx     h
        inx     d
        dcr     b
        jnz     match
        mov     a,m
        cpi     ' '
        jz      found
        cpi     cr
        jz      found
skip:   pop     d
        pop     h
scan:   mov     a,m
        inx     h
        cpi     '$'
        jnz     scan
        jmp     next
found:  pop     h
        pop     d
print:  mvi     c,9
        jmp     bdos

index:  lxi     d,menu
        jmp     print
unknown:lxi     d,bad
        jmp     print
bad:    db      'Unknown topic. Type HELP80 to list commands.',cr,lf,'$'

menu:   db      'MP/M-80 II   Command help',cr,lf,cr,lf
        db      '  Files       DIR   SDIR   TYPE   MORE   DUMP',cr,lf
        db      '              PIP   REN    ERA    ERAQ   SET',cr,lf
        db      '  Editing     ED    EDIX',cr,lf
        db      '  Disks       SHOW  STAT   DSKRESET  DFORM  HDMAINT',cr,lf
        db      '  Console     USER  CONSOLE  CLS   HELP80   VER80',cr,lf
        db      '  Processes   MPMSTAT   ABORT   TOD   SCHED   SUBMIT',cr,lf
        db      '  Tools       ASM80   HEXCOM   PRLCOM   RDT',cr,lf
        db      '  Printing    PRINTER   SPOOL   STOPSPLR',cr,lf,cr,lf
        db      'Type HELP80 command for details. Try HELP80 PIP.',cr,lf
        db      'Ctrl+Alt+1 and Ctrl+Alt+2 switch consoles.',cr,lf,'$'

topics: db      'ABORT name [console]',cr,lf
        db      'Stop a process. Use MPMSTAT to check its name and console.',cr,lf
        db      '  ABORT TOD 0    Stop TOD on console 0. Changes may be lost.',cr,lf,'$'
        db      'ASM80 name',cr,lf
        db      'Assemble 8080 source into Intel HEX.',cr,lf
        db      '  ASM80 DEMO     Read DEMO.ASM and write DEMO.HEX.',cr,lf,'$'
        db      'CLS',cr,lf
        db      'Clear this console and return the cursor to the top left.',cr,lf,'$'
        db      'CONSOLE',cr,lf
        db      'Display the console number. USER shows the user area.',cr,lf
        db      'Ctrl+Alt+1 selects console 0. Ctrl+Alt+2 selects console 1.',cr,lf,'$'
        db      'DFORM drive: [320|720|1440] [V|Q]',cr,lf
        db      'Erase a floppy and install the loader. Default 320K, verified.',cr,lf
        db      '  DFORM B: [720]   Format B: at 720K. Q skips verification.',cr,lf,'$'
        db      'DIR [filespec]',cr,lf
        db      'List files in the current user area. Use SDIR for details.',cr,lf
        db      '  DIR B:         List drive B.',cr,lf
        db      '  DIR *.ASM      List assembly sources on the current drive.',cr,lf,'$'
        db      'DSKRESET [drives]',cr,lf
        db      'Reset the selected drives or omit the list to reset all.',cr,lf
        db      '  DSKRESET B     Reset drive B.',cr,lf,'$'
        db      'DUMP filename',cr,lf
        db      'Display file bytes in hexadecimal.',cr,lf
        db      '  DUMP DEMO.COM',cr,lf,'$'
        db      'ED filename [drive:]',cr,lf
        db      'Edit text by line. ED replaces matching backup and work files.',cr,lf
        db      '  ED NOTES.TXT   A reads lines. E saves and exits.',cr,lf,'$'
        db      'EDIX filename',cr,lf
        db      'Full screen. Ctrl-S saves, Ctrl-Q quits, Ctrl-F searches.',cr,lf
        db      '  EDIX NOTES.TXT',cr,lf,'$'
        db      'ERA filespec',cr,lf
        db      'Erase matching files. Check the names with DIR first.',cr,lf
        db      '  ERA OLD.TXT    Use ERAQ to confirm each deletion.',cr,lf,'$'
        db      'ERAQ filespec',cr,lf
        db      'Ask before erasing each matching file.',cr,lf
        db      '  ERAQ *.BAK',cr,lf,'$'
        db      'HDMAINT',cr,lf
        db      'Prepare or inspect a hard disk. Use its MP/M drive letter.',cr,lf
        db      'Boot from floppy to edit. Back up the disk before writing.',cr,lf,'$'
        db      'HELP80 [command]',cr,lf
        db      'List the commands on disk A or look up one command.',cr,lf
        db      '  HELP80 REN     Show how to rename a file.',cr,lf,'$'
        db      'HEXCOM name',cr,lf
        db      'Convert Intel HEX to a COM program.',cr,lf
        db      '  HEXCOM DEMO    Read DEMO.HEX and write DEMO.COM.',cr,lf,'$'
        db      'MORE filename',cr,lf
        db      'Page through text. Space continues. Q or Ctrl-C quits.',cr,lf
        db      '  MORE NOTES.TXT',cr,lf,'$'
        db      'MPMSTAT',cr,lf
        db      'Inspect processes, memory, queues and console assignments.',cr,lf
        db      'Use ABORT name console to stop a process.',cr,lf,'$'
        db      'PIP destination=source',cr,lf
        db      'Copy files. Put the destination first.',cr,lf
        db      '  PIP COPY.TXT=SEED.TXT',cr,lf
        db      '  PIP B:=*.ASM   Copy all matching sources to drive B.',cr,lf
        db      '  PIP LST:=NOTES.TXT   Print on LPT1.',cr,lf
        db      '  PIP RX.TXT=RDR:      Read COM1 until Ctrl-Z.',cr,lf
        db      '  PIP PUN:=NOTES.TXT   Punch to COM1 with NUL padding.',cr,lf,'$'
        db      'PRINTER [number]',cr,lf
        db      'Display or select printer 0 (LPT1) for this console.',cr,lf
        db      '  PRINTER 0',cr,lf,'$'
        db      'PRLCOM name',cr,lf
        db      'Convert a relocatable PRL to a COM program.',cr,lf
        db      '  PRLCOM DEMO    Read DEMO.PRL and write DEMO.COM.',cr,lf,'$'
        db      'RDT',cr,lf
        db      'Start the 8080 debugger. D displays memory.',cr,lf,'$'
        db      'REN newname=oldname',cr,lf
        db      'Rename a file on the same drive. Give the new name first.',cr,lf
        db      '  REN NEW.TXT=OLD.TXT',cr,lf,'$'
        db      'SCHED MM/DD/YY HH:MM command',cr,lf
        db      'Schedule up to 62 command characters. Check TOD first.',cr,lf
        db      '  SCHED 12/31/26 18:00 VER80',cr,lf,'$'
        db      'SDIR [filespec] [options]',cr,lf
        db      'List detailed directory entries. Options use square brackets.',cr,lf
        db      '  SDIR *.ASM     List assembly sources.',cr,lf
        db      '  SDIR [RO]      List read-only files.',cr,lf,'$'
        db      'SET filespec [attributes]',cr,lf
        db      'Set file attributes. Include the square brackets.',cr,lf
        db      '  SET NOTES.TXT [RO]    Make the file read-only.',cr,lf
        db      '  SET NOTES.TXT [RW]    Allow writes again.',cr,lf,'$'
        db      'SHOW [drive:]',cr,lf
        db      'Display disk space and drive status.',cr,lf
        db      '  SHOW A:        Show free space on drive A.',cr,lf,'$'
        db      'SPOOL filename',cr,lf
        db      'Print in the background. Append [D] to delete after printing.',cr,lf
        db      '  SPOOL NOTES.TXT',cr,lf,'$'
        db      'STAT [filespec]',cr,lf
        db      'Display disk or file statistics.',cr,lf
        db      '  STAT *.ASM',cr,lf,'$'
        db      'STOPSPLR [console]',cr,lf
        db      'Stop the current spooler or specify one console digit.',cr,lf
        db      '  STOPSPLR 0',cr,lf,'$'
        db      'SUBMIT name [arguments]',cr,lf
        db      'Run a text file of commands, one per line.',cr,lf
        db      '  SUBMIT BATCH   Run BATCH.SUB.',cr,lf,'$'
        db      'TOD [P]',cr,lf
        db      'Show the date and time. TOD P updates until a key is pressed.',cr,lf
        db      '  TOD 12/31/26 23:59:30    Press a key to set the clock.',cr,lf,'$'
        db      'TYPE filename',cr,lf
        db      'Display a text file. Use MORE for longer files.',cr,lf
        db      '  TYPE NOTES.TXT',cr,lf,'$'
        db      'USER [number]',cr,lf
        db      'Show the current user area or select one from 0 to 15.',cr,lf
        db      '  USER 3         Switch to area 3 on this console.',cr,lf,'$'
        db      'VER80',cr,lf
        db      'Show MP/M and BDOS versions, CPU mode and available memory.',cr,lf,'$'
        db      0
        end
