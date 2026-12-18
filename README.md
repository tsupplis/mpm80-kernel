# MP/M-80 II V2.0 for IBM PCs and compatibles with a NEC V20/V30 (Experimental)

This port boots Digital Research MP/M II directly on an IBM PC or XT.
The kernel and all 34 MP/M commands build from source. The distribution includes three pairs of disk images.

This is a fun project trying to resolve the architecture mismatch of the hardware banking of MPM with a PC architecture and V20... It works but very slowly due to memory sharing by replication between banks (already reduced to 4K):

- Ownership: eliminate unnecessary replication.
- Lifecycle: eliminate initialization-only replication.
- Change tracking: eliminate unchanged replication.

## Synopsis

- MP/M-80 runs in the V20/V30's 8080 mode and requires at least 256 KiB of RAM.
- Each of the two application banks has a 56.2K transient program area (TPA). Both consoles start in user 0 on the boot drive.
- Ctrl+Alt+1 and Ctrl+Alt+2 switch consoles. You can leave EDIX open on one console and run another program on the other.
- `USER` selects a file area. `CONSOLE` identifies the current session.
- Disk A contains all 34 MP/M commands as page-relocatable `.PRL` files. Disk B carries the development tools and libraries. MP/M also loads resident processes for `MPMSTAT`, `ABORT` and `SCHED`.

[Build from source and run regression tests](BUILD.md) · [MP/M II patch notes](patch.md)

## Distribution and visual boot

| Capacity | OS disk (A) | Development disk (B) |
| --- | --- | --- |
| 320 KiB | `mpm80-320.img` | `mpm80-320-dev.img` |
| 720 KiB | `mpm80-720.img` | `mpm80-720-dev.img` |
| 1440 KiB | `mpm80-1440.img` | `mpm80-1440-dev.img` |

- Put the PCE IBM PC/XT and VGA ROMs in `media/rom/` or set `PCE_ROM_DIR`. The ROMs listed in `media/mpm80.cfg` are kept out of Git and the archive.
- Run `make` and then `./media/mpm80 320` from the repository root. Use `720` or `1440` for the other images. The launcher reads `media/mpm80.cfg` and mounts both disks for writing.
- `make images` copies all six images to the project root. `make dist` also creates `disks.zip`.
- From the extracted archive, set `PCE_ROM_DIR` and run `./mpm80 320`.
- At the prompt, try `HELP80`, `VER80` or `DIR B:`.

## Boot

Each OS disk contains the two-console kernel as `MPM.SYS` in user 0.
The floppy and hard disk loaders try `CPM.SYS`, then `CCPM.SYS`, then
`MPM.SYS`. Use a disk without either higher-priority file to boot MP/M.
Run `make test` to boot the 320 KiB pair.

MP/M sets the system drive and both consoles' initial drive from the boot
unit passed by the loader. The supplied floppy loader always loads from A:.
With two floppy drives, a hard disk loader passing `80h` selects C: and
`81h` selects D:. With one floppy, the first hard disk is B:.

Changing drives at the prompt affects only that console's working drive.
The system drive stays fixed until reboot. The temporary-file drive remains A:.

The following session was captured on the 320 KiB image under PCE.

```text
Loading MPM.SYS..

MP/M II V2.0
Copyright (C) 1981, Digital Research
0A>ver80
MP/M II Version (2.0)
BDOS Version (3.0)
Machine (8080)
XBDOS Entry (0xEBE6)
TPA Limit (0xE1FD)
TPA Size (56.2K)
0A>
```

## User areas and consoles

The number in `0A>` is the current user area. The letter is the current
drive. `USER` displays the current number and `USER n` selects an area
from 0 to 15.

```text
0A>user 3
User Number = 3
3A>console
Console = 0
3A>user 0
User Number = 0
0A>
```

Both consoles initially see the same files. Changing the user area on one
console leaves the other console's selection alone.

### Switching consoles

Use the top-row digits to switch consoles. Line 25 shows the active console.

| Keys | Console | Initial prompt |
| --- | --- | --- |
| Ctrl+Alt+1 | 0 | `0A>` |
| Ctrl+Alt+2 | 1 | `0A>` |

Leave an edit open on console 0 and switch to console 1. Run `VER80`
or open a different file with EDIX. Ctrl+Alt+1 returns to the
first editor with the unsaved changes intact.

### Inspecting and stopping programs

Run `MPMSTAT` on either console to see processes, queues, console
assignments and memory use. Both `MPMSTAT` and `ABORT` are resident.
They work from either user area without a free application bank.

To stop a program from the other console, use `ABORT name console`.
For example, if `MPMSTAT` shows `TOD` on console 0, type `ABORT TOD 0`
on console 1. The number identifies the console, independent of the
current user area. ABORT can discard unsaved work.

### Clock and scheduled commands

MP/M reads the PC's real-time clock once at boot. The supplied
PCE configuration uses local time. If the BIOS cannot supply a valid date
and time, MP/M starts at midnight on September 14, 1981.

The PC timer advances the MP/M clock after boot. Use `TOD` to read it
or `TOD P` for a continuous display. Press a key to return to the prompt.
Setting the time with TOD changes only the running MP/M session.

To try the scheduler on console 0, enter the first command and press a
key when prompted. Enter the second command before midnight and leave
the prompt free. VER80 should run at the start of January 1.

```text
TOD 12/31/81 23:59:30
SCHED 01/01/82 00:00 VER80
```

Use a space after the time. SCHED accepts up to 62 characters for the
command and its arguments. It rejects longer commands before queueing.

TOD and SCHED use `MM/DD/YY`. Years `80`–`99` mean 1980–1999 and
`00`–`79` mean 2000–2079. `SHOW LABEL:` and `SDIR` display the last
two digits of the year for disk labels and file timestamps. `DIR` lists
filenames without timestamps.

## Command-line editing

Each TMP keeps the last nonempty command on its own console. Switching
consoles preserves the unfinished line and cursor position.

| Action | Keys |
| --- | --- |
| Recall on an empty line, otherwise move to the end | Up or Ctrl-W |
| Move left or right | Left or Ctrl-A, Right or Ctrl-F |
| Go to the beginning or end | Home or End. Ctrl-B toggles between them. |
| Delete the previous character | Backspace or Ctrl-H |
| Delete at the cursor | Delete or Ctrl-G |
| Delete to the beginning or end | Ctrl-X or Ctrl-K |
| Discard the line | Ctrl-U or Ctrl-C |
| Retype the line | Ctrl-R |
| Continue on the next row | Ctrl-E |

Press Return to submit a command. At 126 characters you can still edit
the line. SUBMIT does not replace the recalled command. Programs using
BDOS function 10 retain the MP/M line editor. EDIX has its own editing keys.

## Tools

Type `HELP80` for a one-screen index of the commands on A. Use the
full command name to look up syntax and examples from either console.
You can run `HELP80` from either drive.

```text
0A>help80 ren
REN newname=oldname
Rename a file on the same drive. Give the new name first.
  REN NEW.TXT=OLD.TXT
```

The TMP passes commands to the MP/M command line interpreter (CLI).
`DIR`, `USER`, `CONSOLE`, `PIP`, `SUBMIT`, `HELP80`, `VER80`, `ED` and `EDIX`
have the SYS attribute in user 0. They are available from every user area.
Plain `DIR` hides these files and reports `System Files Exist`.

The CLI checks the working drive first. If it cannot find the command there,
it checks the system drive for a SYS command. An explicit drive restricts
the search to that drive. For example, at `3B>`, `VER80` runs from A: and
returns to `3B>`, while `B:VER80` searches only B:.

| OS disk (A) | Function |
| --- | --- |
| `ABORT name [console]` | Stop a process on the specified console or the current one |
| `ASM80` | Assemble 8080 source into Intel HEX |
| `CLS` | Clear the screen and home the cursor |
| `CONSOLE` | Display the console number |
| [`DFORM B: [720]`](commands/dform/dform.asm) | Format a floppy, install the loader and verify the disk |
| `DIR` or `DIR B:` | List files in the current user area on the selected drive |
| `DSKRESET [drives]` | Reset the selected drives, or all drives if omitted |
| `DUMP filename` | Display a hexadecimal dump of a file |
| `ED filename` | Line editor |
| [`EDIX filename`](commands/edix/edix.plm) | Full-screen editor. Ctrl-S saves, Ctrl-Q quits. |
| `ERA filespec` | Erase matching files |
| `ERAQ filespec` | Ask for confirmation before erasing each matching file |
| [`HDMAINT`](commands/hdmaint/README.md) | Create, verify or maintain a hard disk partition |
| [`HELP80 [command]`](commands/help80/help80.asm) | List commands by task or look up one command |
| `HEXCOM NAME` | Convert `NAME.HEX` to `NAME.COM` |
| [`MORE filename`](commands/more/more.plm) | Page through text. Q or Ctrl-C quits. |
| `MPMSTAT` | Show processes, queues, console assignments and memory allocation |
| `PIP COPY.TXT=SEED.TXT` | Copy a file |
| `PRINTER [n]` | Display or select the logical printer number |
| `PRLCOM name` | Convert a `.PRL` file to a `.COM` file |
| `RDT` | MP/M debugger for 8080 programs |
| `REN NEW.TXT=OLD.TXT` | Rename a file |
| `SCHED MM/DD/YY HH:MM command` | Schedule a command for a specified date and time |
| `SDIR` | List directory entries with sorting and selection options |
| `SET` | Set file attributes, protection and directory labels |
| `SHOW` | Display drive characteristics, users, labels or free space |
| `SPOOL filename` | Send a file to the print spooler |
| `STAT` | Disk and file status |
| `STOPSPLR [console]` | Stop the spooler on the specified console or the current one |
| `SUBMIT BATCH` | Run the batch commands in `BATCH.SUB` |
| `TOD [P]` | Display the date and time once or continuously. Use `TOD MM/DD/YY HH:MM:SS` to set the clock. |
| `TYPE filename` | Display a text file |
| `USER [n]` | Display or select a user area from 0 to 15 |
| `VER80` | MP/M and BDOS versions, CPU mode, XBDOS address and TPA size |

- PIP reuses `NAME.$$$` for each copy to `NAME.EXT`, or `NAME.$P$` for a
  literal `NAME.$$$` destination. An interrupted copy can leave this work file
  behind. Retrying replaces it automatically. Keep other files under different
  names. PIP refuses a copy if the work file is itself an input.
- `PRLCOM DEMO` converts `DEMO.PRL` to `DEMO.COM`. Supply a second name to choose the output. PRLCOM writes `.$CM` on the destination drive and keeps the previous output as `.$BK` during replacement. It refuses to overwrite an existing work or backup file.
- ED accepts one filename and an optional destination drive. ED reserves `.BAK` and `.$$$` and deletes matching backup and work files during setup. Keep any files you need under other names.
- EDIX wraps at column 80. Up/Down move by screen row, Home/End by file line. Ctrl-B marks text for Ctrl-C (copy), Ctrl-X (cut) or Ctrl-V (paste).
- Ctrl-F opens the EDIX search prompt. Ctrl-S toggles case matching there.
- The MP/M commands build from `commands/`. Resident process sources are in `kernel/rsp/`.

Disk B includes copies of `ASM80`, `ED`, `HEXCOM`, `PIP` and `SUBMIT` from disk A,
plus 12 CP/M `.COM` tools, two libraries and `BCLOAD` from `dev/`. MP/M looks for
a `.PRL` first, then a `.COM`. From `0A>`, try `B:MBASIC80` and type
`SYSTEM` to return to MP/M.

| Development disk (B) | Function |
| --- | --- |
| `ASM80` | Assemble 8080 source into Intel HEX |
| `BASCOM` | Microsoft BASIC compiler |
| `BASLIB.REL` | BASIC library for programs that use the shared runtime |
| `BCLOAD` | Linker header for BASIC programs that use BRUN |
| `BRUN` | Microsoft BASIC runtime |
| `ED filename` | Line editor |
| `HEXCOM NAME` | Convert `NAME.HEX` to `NAME.COM` |
| `LIB80` | Digital Research relocatable library manager |
| `LINK80` | Digital Research linker |
| `MAC80` | Macro assembler for absolute code, local revision 2.1 of Digital Research MAC 2.0 |
| `MBASIC80` | Microsoft BASIC-80 5.21 interpreter |
| `MSL80` | Microsoft LINK-80 linker |
| `MSLIB80` | Microsoft library manager |
| `MSM80` | Microsoft Macro-80 assembler |
| `OBASIC` | Microsoft BASIC 4.51 interpreter |
| `OBSLIB.REL` | BASIC library for standalone programs compiled with `/O` |
| `PIP COPY.TXT=SEED.TXT` | Copy a file |
| `RMAC80` | Digital Research relocating macro assembler |
| `SID80` | Digital Research SID 1.4 debugger |
| `SUBMIT BATCH` | Run the batch commands in `BATCH.SUB` |

- On the 320 KiB pair, A has 78 KiB free and B has 14 KiB. Keep larger projects on A or use the 720 or 1440 KiB pair.
- `ASM80` removes the old `.HEX` and `HEXCOM` removes the old `.COM` once setup succeeds. A failed build leaves no output under that name. Missing input, a read-only target or an occupied work file leaves the previous output intact.
- `MAC80 PROG` writes `.HEX`, `.PRN` and `.SYM` files. Use `MAC80 PROG $SZ` to suppress the symbol file.
- To build a standalone `DEMO.BAS` on B, switch to `B:`, run `BASCOM DEMO=DEMO/O`, then `MSL80 DEMO.COM/N,DEMO/E` and `DEMO`. Name the output explicitly because MSL80 defaults to `.CPM`.
- To use BRUN instead, compile with `BASCOM DEMO=DEMO` and use the same link and run commands. Keep `BCLOAD` on the current disk when linking.

## Printing and serial transfers

Both consoles share printer 0 (LPT1). The supplied PCE configuration
appends output to `printer.txt` beside the launcher, in `media/` when
running from the source tree. The file survives a restart.

| Command | Effect |
| --- | --- |
| `PRINTER 0` | Select the configured printer for this console |
| `PIP LST:=NOTES.TXT` | Print in the foreground, preserving tabs |
| `SPOOL NOTES.TXT` | Return to the prompt and print in the background, expanding tabs |
| `STOPSPLR 0` | Cancel a job started on console 0 from either console |

`SPOOL` holds one application bank while printing. The printer belongs
to one job at a time. If PIP reports `PRINTER BUSY`, retry after that
job finishes. Append `[D]` to a single filename to delete that file after
printing. In `SPOOL ONE.TXT[D] TWO.TXT`, only ONE.TXT is deleted. A
cancelled or failed print leaves the unfinished file in place. Wildcards
are invalid with `[D]`.

`STOPSPLR` without a number targets the current console. Use one digit
(`0` or `1` on this system). `01` is rejected.

COM1 runs at 9600 baud, 8 data bits, no parity and one stop bit.
Connect a host program in raw mode to the pseudo-terminal that PCE
reports as `char-pty` at startup. Use one transfer at a time across
the two consoles. COM1 is polled and has no flow control.

- `PIP RX.TXT=RDR:` waits for input. Send the text after the
  `Reading RDR:` message and finish with Ctrl-Z (1Ah).
  Press Ctrl-C while waiting for input. Answer `Y` at the MP/M prompt to abort
  and keep the original file, or `N` to continue receiving.
- `PIP PUN:=NOTES.TXT` uses the CP/M punch format. It sends 40 NUL
  bytes, the text up to Ctrl-Z, one Ctrl-Z and 40 trailing NUL bytes.

## Disk support

| Media | Drives | Access |
| --- | --- | --- |
| 320 KiB floppy | A, B | `cpm86-320` after converting to logical track order |
| 720 KiB floppy | A, B | `cpm86-720` with LibDsk |
| 1440 KiB floppy | A, B | `cpm86-1440` with LibDsk |
| Hard disk | Up to two, following the floppies | One Digital Research type DBh partition per disk. Boot from floppy to make changes with HDMAINT. |

- For host access with cpmtools, use the supplied `diskdefs`. For 320 KiB images, run `tools/pack_floppy_order.py` with `untwist` before editing and `twist` afterwards.
- All three floppy pairs have booted under PCE and passed `DIR B:`. DFORM has been tested with all three capacities.

### Format a floppy

**DFORM erases the entire target disk.** Use a spare floppy in B: and
choose the matching capacity. The default is 320 KiB.

| Capacity | Command |
| --- | --- |
| 320 KiB | `DFORM B:` |
| 720 KiB | `DFORM B: [720]` |
| 1440 KiB | `DFORM B: [1440]` |

Press Y to confirm. DFORM takes exclusive access, formats both sides,
writes the boot sector and loader, then compares every sector with the
expected contents. The boot drive and busy drives are protected.
Ctrl-C interrupts the operation and may leave an incomplete disk.
Run DFORM again before using that disk.

Verification is the default (`[V]`). To skip the read-back pass, use
`[Q]`, for example `DFORM B: [720Q]`. This still formats every track.

To boot the new disk, copy the kernel from user 0 after a successful
format. These commands assume the OS disk is in A:.

```text
0A>PIP B:MPM.SYS=A:MPM.SYS
0A>DIR B:
```

Boot the new disk as A:. Copy any commands you need separately.

### Install MP/M on a blank hard disk

**Back up the disk first. Creating a partition destroys data in the selected range.**
These steps assume two floppy drives and a blank first hard disk, C:.

1. Boot the MP/M floppy in A: and run `HDMAINT` in user 0.
2. Enter `C:`. Check the drive and geometry, then choose `1` to create the partition.
3. Press Enter for the maximum size. Check the cylinder range and type `YES`.
4. After HDMAINT reports successful verification, copy the system and commands.
   The `[R]` option lets PIP read commands marked SYS.

```text
0A>PIP C:MPM.SYS=A:MPM.SYS
0A>PIP C:=A:*.PRL[R]
```

Boot from the first hard disk. Both consoles start at `0C>`.
[HDMAINT](commands/hdmaint/README.md) also supports disks with existing
primary partitions. Booting from a hard disk limits HDMAINT to inspection
and verification.

## IBM PC and V20 adaptation

- The PC loader enters the native kernel (`kernel/mpm80.a86`) at `0051:2500h`. The kernel installs MP/M and the resident BIOS in the highest 64 KiB of conventional memory, switches the V20/V30 to 8080 mode and enters XDOS.
- The 8080 BIOS (`kernel/v20bios.asm`) calls native PC disk, console, printer and serial services. The native routines run outside the 64 KiB 8080 address space.
- The VT52 console reserves 24 lines for applications. Line 25 shows `MP/M-80 II V2.0` and the active console number.
- The PC timer lets MP/M switch between CPU-bound programs. Native calls and system code run to their usual scheduling points. Applications that disable interrupts can still monopolize the CPU.

### Memory map

MP/M runs in bank zero. Each application bank has private memory below
`E200h`. The table shows what a program sees in its bank.

| 8080 address range | Contents |
| --- | --- |
| `0000h–00FFh` | Base page |
| `0100h–E1FCh` | Transient program area |
| `E1FDh–E1FFh` | Jump to XBDOS |
| `E200h–E296h` | End of the BDOS console routines |
| `E297h–EBFFh` | XDOS data, application entry and return paths, dispatch vectors |
| `EC00h–F1FFh` | Resident BDOS header, disk routines and common data |
| `F200h–F4FFh` | Resident portions of ABORT, SCHED and MPMSTAT |
| `F500h–F7FFh` | XIOS, TMP descriptors, system-call stacks and SYSDAT |
| `F800h–FFFFh` | Resident BIOS, disk structures and buffers |

Each TPA contains **57,597 bytes**. `VER80` truncates the size to one decimal
place and reports `56.2K`. Bank zero uses `C400h–E1FFh` for XDOS and BDOS code.
The CPU can fetch kernel instructions there while the application keeps
its own data at the same offsets. See [bank switching and timings](BANKS.md).

### Building from source

The kernel Makefile builds GENSYS, BDOS, XDOS, TMP, XIOS and the native PC code.
The build creates `kernel/obj/mpm/mpm.sys` as an intermediate image.
Use `kernel/mpm.sys` for booting. It includes the PC loader's CMD header.
The memory map is in `kernel/obj/mpm/gensys.log`.

Run `make check` to verify the boot stages, commands and resident modules.
The PCE tests use disposable disks to check both consoles, user areas, file
writes, preemption, process control, the clock, scheduled commands, printing
and serial transfers.

The MP/M II sources come from the Digital Research source kit. The build uses
local copies of the PC drivers and installed development tools. See
[BUILD.md](BUILD.md) for prerequisites and test instructions.

## Phantom files

How do you hide a file in a directory? Give it a name nobody can see.

A tip about `REN` sent us looking for one of these ghosts. We put a
768-byte file called `ONE.TXT` on a test floppy and tried this with the
original MP/M II command.

```text
0A>REN A:=ONE.TXT
0A>
```

No complaint. No `ONE.TXT` either. We looked at the directory on disk
and found the file exactly where we had left it. All eight characters of
its name and all three characters of its extension were spaces.

The clue was `A:`. It's a perfectly good answer to “Which drive?”
The filename parser accepted it, padded the missing name with spaces
and handed it to `REN`. The ghost still occupied disk space.

We got it back by putting the drive on the other side of the equals sign.
`REN SAVED.TXT=A:` gave the phantom a name again. All 768 bytes matched
the original.

Today's `REN` on MP/M-80 refuses a blank destination with
`Not renamed: Invalid File`. The companion CP/M-80 and CP/M-86 ports
also reject blank destinations. You can still rescue an old phantom
on MP/M-80, but you can't make a new one with that trick.

## Companion projects

| Project | Description |
|---------|-------------|
| [cpm86-kernel](https://github.com/tsupplis/cpm86-kernel)     | CP/M-86 1.1 distribution rebuilt from patched and reconstituted sources |
| [cpm80-kernel](https://github.com/tsupplis/cpm80-kernel)     | CP/M-80 2.2 distribution for v20 rebuilt from patched and reconstituted sources |
| [mpm80-kernel](https://github.com/tsupplis/mpm80-kernel)     | MP/M-80 II 2.0 distribution for v20 rebuilt from patched and reconstituted sources |
| [ccpm86-kernel](https://github.com/tsupplis/ccpm86-kernel)         | CCP/M-86 3.1 distribution rebuilt from patched and reconstituted sources |
| [cdos41-kernel](https://github.com/tsupplis/cdos41-kernel)         | Concurrent DOS 4.1 distribution rebuilt from patched and reconstituted sources |
| [cpm86-speedstart](https://github.com/tsupplis/cpm86-speedstart)     | CP/M-86 speedstart example and reconstituted sources |
| [cpm86-crossdev](https://github.com/tsupplis/cpm86-crossdev) | CP/M-86 cross development project (compilers, emulation and tools) |
| [cpm86-hacking](https://github.com/tsupplis/cpm86-hacking)   | CP/M-86 miscellaneous tools and PCE emulator helpers |
| [cpm86-cmdtools](https://github.com/tsupplis/cpm86-cmdtools) | CP/M-86 `.cmd` file manipulation tools |
| [cpm86-ports](https://github.com/tsupplis/cpm86-ports)       | CP/M-86 application ports in C and assembler |
| [cpm86-vi](https://github.com/tsupplis/cpm86-vi)             | STevie vi port for CP/M-86 and PC-DOS |
| [cpm86-msbasic](https://github.com/tsupplis/cpm86-msbasic)   | A recreation of MSBASIC-86 for CP/M-86 and PC-DOS 1.1 from gwbasic sources |
| [cpm86-menu](https://github.com/tsupplis/cpm86-menu)   | A submit replacement and a menu system for submit orchestration for CP/M-86 1.1 |
| [cpm86-make](https://github.com/tsupplis/cpm86-make)   | A simple submit based make tool for CP/M-86 |
| [pcdos11-hacking](https://github.com/tsupplis/pcdos11-hacking) | PC-DOS 1.1 distribution, tools and notes |
| [msdos40-kernel](https://github.com/tsupplis/msdos40-kernel) | MS-DOS 4.0 distribution, tools and notes |

## License

CP/M-derived material is covered by the [CP/M license](LICENSE.md); other material uses the [MIT license](LICENSE-bis.md), unless specified otherwise in a subdirectory.
