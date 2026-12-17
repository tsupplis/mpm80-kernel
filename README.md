# MP/M-80 II V2.0 for IBM PCs and compatibles with a NEC V20/V30

This port boots Digital Research MP/M II directly on an IBM PC or XT
with a NEC V20 or V30. The kernel and all 28 commands build from source.

[Build and test](BUILD.md) · [Patch notes](patch.md)

## Synopsis

- The processor runs MP/M in 8080 mode. The PC firmware and native drivers handle the console and disks.
- The minimum memory requirement is 80 KiB. The supplied PCE configuration uses 128 KiB.
- The initial port has one console and one unbanked user segment. `VER80` reports a 37.9K transient program area (TPA).
- The Terminal Message Processor (TMP) starts at `0A>`. Use `USER` to change file areas and `CONSOLE` to display the console number.
- The OS disk includes EDIX for full-screen editing, PIP for copying files and SUBMIT for batch jobs. All commands on both disks are page-relocatable `.PRL` files.

## Distribution and visual boot

| Capacity | OS disk (A) | Development disk (B) |
| --- | --- | --- |
| 320 KiB | `mpm80-320.img` | `mpm80-320-dev.img` |
| 720 KiB | `mpm80-720.img` | `mpm80-720-dev.img` |
| 1440 KiB | `mpm80-1440.img` | `mpm80-1440-dev.img` |

For PCE, place the ROMs listed in `media/mpm80.cfg` in `media/rom/`
or set `PCE_ROM_DIR` to their directory. The ROMs are kept out of Git.
From the source directory, build the disks and start PCE with the 320 KiB pair.

```sh
make
./media/mpm80 320
```

Use `720` or `1440` to select another pair. The launcher reads
`media/mpm80.cfg` and mounts both images for writing. Keep a copy of
any disk you want to preserve.

`make images` also copies the six images to the project root.
`make dist` packages them in `disks.zip`. From the extracted archive,
set `PCE_ROM_DIR` to the directory containing the PC/XT and VGA ROMs
and run `./mpm80 320`. The archive omits the ROMs.

## Boot

The boot track loads **`CPM.SYS`**. On the MP/M disk, that file is a
byte-for-byte copy of `kernel/mpm.sys`. The filename lets the original PC
loader start MP/M directly. Keep a single copy in user 0 on drive A.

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

From the source tree, run `make test-dual` to boot a separate 320 KiB
image with 256 KiB of PC RAM. Use the top-row digits to switch
consoles. **Ctrl+Alt+1** selects console 0 and **Ctrl+Alt+2** selects
console 1. The bottom row identifies the console. The prompts
start at `0A>` and `1A>` respectively.

Leave an edit open on console 0 and switch to console 1. Run `USER 0`
to use `VER80` or open a different file with EDIX. Ctrl+Alt+1 returns to the
first editor with the unsaved changes intact.

Each application bank has a 48.2K TPA. The PC timer lets MP/M switch
between CPU-bound programs in the two user banks. On each eligible tick,
XIOS checks for a console switch and enters the MP/M dispatcher. Native
calls and system code run to their usual scheduling points. Applications
that disable interrupts can still monopolize the CPU.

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

## Tools

### OS disk (A)

| Command | Function |
| --- | --- |
| `DIR` or `DIR B:` | List files in the current user area on the selected drive |
| `USER [n]` | Display or change the current user area |
| `CONSOLE` | Display the console number |
| `PIP COPY.TXT=SEED.TXT` | Copy a file |
| `SUBMIT BATCH` | Run the commands in `BATCH.SUB` |
| `STAT` | Display disk and file status |
| `VER80` | Show the MP/M and BDOS versions, processor mode, XBDOS entry and TPA |
| `EDIX filename` | Edit a text file. Ctrl-F finds text, Ctrl-S saves and Ctrl-Q quits. |

`DIR`, `USER`, `CONSOLE`, `PIP` and `SUBMIT` have the system attribute
in user 0 so they remain available from other user areas. A plain `DIR`
on a fresh disk lists `CPM.SYS`, `STAT.PRL`, `VER80.PRL` and `EDIX.PRL`,
then reports `System Files Exist`.

### Development disk (B)

| Group | Commands |
| --- | --- |
| Development | `ASM80`, `DUMP`, `ED`, `PRLCOM`, `RDT` |
| Files and directories | `ERA`, `ERAQ`, `REN`, `SDIR`, `SET`, `SHOW`, `TYPE` |
| System and processes | `ABORT`, `DSKRESET`, `MPMSTAT`, `SCHED`, `TOD` |
| Printing | `PRINTER`, `SPOOL`, `STOPSPLR` |

These 20 commands are supplied for evaluation. All build and pass their
checksum checks. Some require hardware or resident processes that the
initial system does not provide. The optional resident processes in `kernel/rsp/` are built and checked separately.

## Disk support

The supplied configuration uses two floppy drives. All three image pairs
have booted under PCE and passed `DIR B:`. The automated write tests use
the 320 KiB image.

For host access with cpmtools, use the supplied `diskdefs`. Convert
320 KiB images to logical track order with `tools/pack_floppy_order.py`
before editing, then convert them back to physical order. LibDsk handles
the 720 and 1440 KiB images directly.

The PC hard disk driver supports mounting existing Digital Research
type DBh partitions. Hard disk operation under MP/M remains untested.

## IBM PC and V20 adaptation

The PC loader enters the native kernel at `0051:2500h`. The kernel installs
MP/M and the resident BIOS in the highest 64 KiB of conventional memory,
then switches the processor to 8080 mode and enters XDOS.

| 8080 address range | Contents |
| --- | --- |
| `0000h–98FFh` | User segment, including the base page and the XBDOS jump |
| `9900h–F7FFh` | MP/M II, including XIOS at `C500h` and XDOS at `C600h` |
| `F800h–FFFFh` | Resident BIOS, disk structures and buffers |

### Why the default build reports 37.9K

The 8080 sees a single 64 KiB address space. GENSYS allocates 23.75 KiB to
MP/M, including 11.75 KiB for BDOS and 9 KiB for XDOS. The resident BIOS
takes another 2 KiB. That leaves a 38.25 KiB user segment.

Programs start at `0100h`, after the 256-byte base page. The three-byte
jump to XBDOS starts at `98FDh`. The space between them is **38,909 bytes**,
three bytes short of 38 KiB. `VER80` truncates the result to one decimal
place. Adding PC RAM alone leaves this unbanked layout unchanged.

### Console and disk services

The native disk and video routines run outside the 8080 address space.
The VT52 console reserves 24 lines for applications. Line 25 displays
`MP/M-80 II V2.0`. The single-console build uses blocking keyboard
input. Only the dual build enables timer-based preemption.

## Building from source

The kernel Makefile builds GENSYS, the BDOS and XDOS modules, TMP, XIOS
and the native PC code. GENSYS writes an intermediate system image to
`kernel/obj/mpm/mpm.sys`. Only `kernel/mpm.sys` includes the PC loader's
CMD header. The memory map is in `kernel/obj/mpm/gensys.log`.

The MP/M II sources come from the Digital Research source kit. Each
directory under `commands/` contains its own Makefile, sources and bindings.
The build uses local copies of the PC drivers and installed development tools.

Run `make check` to verify the boot stages, commands and optional resident
modules. The PCE tests boot disposable 320 KiB images, check user areas and
VER80, save a file with EDIX, then verify PIP and SUBMIT copies after shutdown.

## Companion projects

| Project | Description |
|---------|-------------|
| [cpm86-kernel](https://github.com/tsupplis/cpm86-kernel)     | CP/M-86 1.1 distribution rebuilt from patched and reconstituted sources |
| [cpm80-kernel](https://github.com/tsupplis/cpm80-kernel)     | CP/M-80 2.2 distribution for v20 rebuilt from patched and reconstituted sources |
| [mpm80-kernel](https://github.com/tsupplis/mpm80-kernel)     | MP/M-80 II 2.2 distribution for v20 rebuilt from patched and reconstituted sources |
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
