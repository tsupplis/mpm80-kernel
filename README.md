# MP/M-80 II V2.0 for IBM PCs and compatibles with a NEC V20/V30

This port boots Digital Research MP/M II directly on an IBM PC or XT.
The kernel and all 28 commands build from source. The distribution includes three pairs of disk images.

## Synopsis

- MP/M-80 runs in the V20/V30's 8080 mode and requires at least 80 KiB of RAM. The supplied PCE configuration uses 128 KiB.
- The default build has one console and a 37.9K transient program area (TPA). The Terminal Message Processor (TMP) starts at `0A>`.
- The experimental dual build uses 256 KiB of RAM and gives each of two application banks a 48.2K TPA. Ctrl+Alt+1 and Ctrl+Alt+2 switch consoles.
- `USER` selects a file area. `CONSOLE` identifies the current session. In the dual build, you can leave EDIX open on one console and run another program on the other.
- All 28 commands on the OS and development disks are page-relocatable `.PRL` files. The dual build also loads resident processes for `MPMSTAT`, `ABORT` and `SCHED`.

[Build from source and run regression tests](BUILD.md) · [MP/M II patch notes](patch.md)

## Distribution and visual boot

| Capacity | OS disk (A) | Development disk (B) |
| --- | --- | --- |
| 320 KiB | `mpm80-320.img` | `mpm80-320-dev.img` |
| 720 KiB | `mpm80-720.img` | `mpm80-720-dev.img` |
| 1440 KiB | `mpm80-1440.img` | `mpm80-1440-dev.img` |

- Put the PCE IBM PC/XT and VGA ROMs in `media/rom/` or set `PCE_ROM_DIR`. The ROMs listed in `media/mpm80.cfg` are kept out of Git and the archive.
- Run `make` and then `./media/mpm80 320` from the repository root. Use `720` or `1440` for the other images. The launcher reads `media/mpm80.cfg` and mounts both disks for writing.
- `make images` copies all six single-console images to the project root. `make dist` also creates `disks.zip`.
- From the extracted archive, set `PCE_ROM_DIR` and run `./mpm80 320`.
- At the prompt, try `VER80`, `DIR B:` or `CONSOLE`.

## Boot

Work on a copy of the OS disk. The loader searches users 0–15, so keep a single `CPM.SYS` in user 0.
The disk build installs the chosen MP/M kernel under that name for the original PC loader.

| Boot mode | Copy as `CPM.SYS` | Start in PCE from the source tree |
| --- | --- | --- |
| Single console (default) | `kernel/mpm.sys` | `make test` |
| Two consoles (experimental) | `kernel/dual.sys` | `make test-dual` |

The following session was captured on the 320 KiB image under PCE.

```text
Loading CPM.SYS..
MP/M II V2.0
Copyright (C) 1981, Digital Research
0A>ver80
MP/M II Version (2.0)
BDOS Version (3.0)
Machine (8080)
XBDOS Entry (0xDF9C)
TPA Limit (0x98FD)
TPA Size (37.9K)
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

Changing user areas changes which files you see on the same console.
The default build has one interactive session. To change areas while
editing, save with Ctrl-S, quit EDIX with Ctrl-Q and run `USER` at the prompt.

## Experimental dual consoles

Run `make test-dual` to boot `media/mpm80-dual.img` with the 320 KiB development disk.
Use the top-row digits to switch consoles. Line 25 shows the active console.

| Keys | Console | Initial prompt |
| --- | --- | --- |
| Ctrl+Alt+1 | 0 | `0A>` |
| Ctrl+Alt+2 | 1 | `1A>` |

Leave an edit open on console 0 and switch to console 1. Run `USER 0`
to use `VER80` or open a different file with EDIX. Ctrl+Alt+1 returns to the
first editor with the unsaved changes intact.

### Inspecting and stopping programs

Run `MPMSTAT` on either console to see processes, queues, console
assignments and memory use. Both `MPMSTAT` and `ABORT` are resident
in the dual build. They work from either user area without drive B
or a free application bank.

To stop a program from the other console, use `ABORT name console`.
For example, if `MPMSTAT` shows `TOD` on console 0, type `ABORT TOD 0`
on console 1. The number identifies the console, independent of the
current user area. ABORT can discard unsaved work.

### Clock and scheduled commands

The dual build reads the PC's real-time clock once at boot. The supplied
PCE configuration uses local time. If the BIOS cannot supply a valid date
and time, MP/M starts at midnight on September 14, 1981.

The PC timer advances the MP/M clock after boot. Use `B:TOD` to read it
or `B:TOD P` for a continuous display. Press a key to return to the prompt.
Setting the time with TOD changes only the running MP/M session.

To try the scheduler on console 0, enter the first command and press a
key when prompted. Enter the second command before midnight and leave
the prompt free. VER80 should run at the start of January 1.

```text
B:TOD 12/31/81 23:59:30
B:SCHED 01/01/82 00:00 VER80
```

TOD and SCHED use `MM/DD/YY`. Years `80`–`99` mean 1980–1999 and
`00`–`79` mean 2000–2079. Only the dual build loads the resident
scheduler and drives the clock and XDOS delays. The default disk set
stays single-console.

## Command-line editing

The TMP and programs using BDOS function 10 share the MP/M line editor.

| Action | Keys |
| --- | --- |
| Delete previous character | Backspace or Ctrl-H |
| Erase the current input line | Ctrl-X |
| Discard the line and start on the next row | Ctrl-U |
| Retype line | Ctrl-R |
| Continue on next row | Ctrl-E |

Press Return to submit a command. At 100 characters the TMP submits it automatically.
EDIX reads the keyboard directly and has its own editing keys.

## Tools

The TMP passes commands to the MP/M command line interpreter (CLI).
`DIR`, `USER`, `CONSOLE`, `PIP` and `SUBMIT` have the system attribute
in user 0 so they remain available from other user areas. A plain `DIR`
on a fresh OS disk lists `CPM.SYS`, `STAT.PRL`, `VER80.PRL` and `EDIX.PRL`,
then reports `System Files Exist`.

| OS disk (A) | Function |
| --- | --- |
| `CONSOLE` | Display the console number |
| `DIR` or `DIR B:` | List files in the current user area on the selected drive |
| [`EDIX filename`](commands/edix/edix.plm) | Full-screen editor. Ctrl-S saves, Ctrl-Q quits. |
| `PIP COPY.TXT=SEED.TXT` | Copy a file |
| `STAT` | Disk and file status |
| `SUBMIT BATCH` | Run the batch commands in `BATCH.SUB` |
| `USER [n]` | Display or select a user area from 0 to 15 |
| `VER80` | MP/M and BDOS versions, CPU mode, XBDOS address and TPA size |

- EDIX wraps at column 80. Up/Down move by screen row, Home/End by file line. Ctrl-B marks text for Ctrl-C (copy), Ctrl-X (cut) or Ctrl-V (paste).
- Ctrl-F opens the EDIX search prompt. Ctrl-S toggles case matching there.

From `0A>`, prefix development commands with `B:`, as in `B:SHOW SPACE:`.
In the dual build, `MPMSTAT` and `ABORT` also work directly at the prompt.

| Development disk (B) | Function |
| --- | --- |
| `ABORT name [console]` | Stop a process on the specified console or the current one |
| `ASM80` | Assemble 8080 source into Intel HEX |
| `DSKRESET [drives]` | Reset the selected drives, or all drives if omitted |
| `DUMP filename` | Display a hexadecimal dump of a file |
| `ED filename` | Line editor |
| `ERA filespec` | Erase matching files |
| `ERAQ filespec` | Ask for confirmation before erasing each matching file |
| `MPMSTAT` | Show processes, queues, console assignments and memory allocation |
| `PRINTER [n]` | Display or select the logical printer number |
| `PRLCOM name` | Convert a `.PRL` file to a `.COM` file |
| `RDT` | MP/M debugger for 8080 programs |
| `REN NEW.TXT=OLD.TXT` | Rename a file |
| `SCHED MM/DD/YY HH:MM command` | Schedule a command for a specified date and time (dual build) |
| `SDIR` | List directory entries with sorting and selection options |
| `SET` | Set file attributes, protection and directory labels |
| `SHOW` | Display drive characteristics, users, labels or free space |
| `SPOOL filename` | Send a file to the print spooler |
| `STOPSPLR [console]` | Stop the spooler on the specified console or the current one |
| `TOD [P]` | Display the date and time once or continuously. Use `TOD MM/DD/YY HH:MM:SS` to set the clock. |
| `TYPE filename` | Display a text file |

- The development commands are supplied for evaluation. Both builds lack physical printer output. Only the dual build advances the clock and runs the resident scheduler.
- Command sources are in `commands/`. Each command has its own Makefile, sources and bindings. The resident process sources are in `kernel/rsp/`.

## Disk support

| Media | Drives | Access |
| --- | --- | --- |
| 320 KiB floppy | A, B | `cpm86-320` after converting to logical track order |
| 720 KiB floppy | A, B | `cpm86-720` with LibDsk |
| 1440 KiB floppy | A, B | `cpm86-1440` with LibDsk |
| Hard disk | Up to two, following the floppies | Existing Digital Research type DBh partitions. Untested under MP/M. |

- For host access with cpmtools, use the supplied `diskdefs`. For 320 KiB images, run `tools/pack_floppy_order.py` with `untwist` before editing and `twist` afterwards.
- All three floppy pairs have booted under PCE and passed `DIR B:`. The automated write tests use 320 KiB images.

## IBM PC and V20 adaptation

- The PC loader enters the native kernel (`kernel/mpm80.a86`) at `0051:2500h`. The kernel installs MP/M and the resident BIOS in the highest 64 KiB of conventional memory, switches the V20/V30 to 8080 mode and enters XDOS.
- The 8080 BIOS (`kernel/v20bios.asm`) calls native PC disk and console services. The native routines run outside the 64 KiB 8080 address space.
- The VT52 console reserves 24 lines for applications. Line 25 shows `MP/M-80 II V2.0` and, in the dual build, the active console number.
- The single-console build uses blocking keyboard input. In the dual build, the PC timer lets MP/M switch between CPU-bound programs. Native calls and system code run to their usual scheduling points. Applications that disable interrupts can still monopolize the CPU.

### Why the default build reports 37.9K

| 8080 address range | Contents |
| --- | --- |
| `0000h–98FFh` | User segment, including the base page and the XBDOS jump |
| `9900h–F7FFh` | MP/M II, including XIOS at `C500h` and XDOS at `C600h` |
| `F800h–FFFFh` | Resident BIOS, disk structures and buffers |

The 8080 sees a single 64 KiB address space. GENSYS allocates 23.75 KiB to
MP/M, including 11.75 KiB for BDOS and 9 KiB for XDOS. The resident BIOS
takes another 2 KiB. That leaves a 38.25 KiB user segment.

Programs start at `0100h`, after the 256-byte base page. The three-byte
jump to XBDOS starts at `98FDh`. The space between them is **38,909 bytes**,
three bytes short of 38 KiB. `VER80` truncates the result to one decimal
place. Adding PC RAM alone leaves this unbanked layout unchanged.

### Building from source

The kernel Makefile builds GENSYS, BDOS, XDOS, TMP, XIOS and the native PC code.
The default build creates `kernel/obj/mpm/mpm.sys` as an intermediate image.
Use `kernel/mpm.sys` for booting. It includes the PC loader's CMD header.
The memory map is in `kernel/obj/mpm/gensys.log`.

Run `make check` to verify the boot stages, commands and optional resident
modules. The PCE tests boot disposable 320 KiB images, check user areas and
VER80, save a file with EDIX, then verify PIP and SUBMIT copies after shutdown.

The MP/M II sources come from the Digital Research source kit. The build uses
local copies of the PC drivers and installed development tools. See
[BUILD.md](BUILD.md) for prerequisites, `make check` and `make check-dual`.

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
