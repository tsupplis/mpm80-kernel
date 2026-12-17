# Building MP/M-80

Use Make, Python 3, Perl, cpmtools with LibDsk, tnylpo, the ISIS Intel tools
with PL/M-80 3.1, and the installed cpm86_asm86, cpm86_gencmd, pcdev_hexcom
and pcdev_h862bin commands. Run Make in a terminal. The ISIS setup needs
PL/M-80 on F1 (or PLM80DIR), ASM80 on F2 and LINK, LOCATE, OBJHEX and
PLM80.LIB on F3. The local MAC, RMAC and LINK executables in dev/ run
under tnylpo during the build. The development disk includes the local
`.com` tools, `.rel` libraries and `bcload` header in `dev/`, plus the
ASM80, ED, HEXCOM, PIP and SUBMIT PRLs. The OS disk contains the kernel and all 31 PRLs.

| Target | Result |
| --- | --- |
| `make` | Build the kernel, commands and three pairs of images in media/ |
| `make images` | Copy the images to the project root |
| `make check` | Check boot stages, PRLs, RSP/BRS modules, both consoles, disk writes, preemption and scheduling |
| `make test` | Launch PCE with the 320K disks |
| `make test-720` or `make test-1440` | Launch the corresponding disk pair |
| `make dist` | Package the disk pairs, launcher and kernel in disks.zip |
| `make clean` | Remove build outputs, including writable images |

The media build checks the SHA-256 of `dev/mac80.com` and generates
`media/mac80.com` for disk B. MAC 2.0 normally closes the listing or
symbol file twice, which triggers MP/M's FCB checksum check and leaves
HEX output unfinished. The disk B copy replaces the first CALL at
2C8Bh with three NOPs and keeps the final close at 2CB6h. Kernel and
command builds continue to use the original assembler.

Run `make -C commands/edix check` for one command. Each command owns its
Makefile, sources and bindings. The commands/ Makefile delegates to them.

The tests and launcher use pce-ibmpc with a V20 and VGA. Use the ROMs in
media/rom/ or set PCE_ROM_DIR to the ROM directory. The archive omits ROMs.
The launcher mounts writable disks. The regression uses temporary copies.

## CP/M and MP/M commands

Keep source copies local to each command. A COM starts at 0100h. A PRL
needs a relocation map for code, data and references to its own page zero.
GENMOD compares two builds one page apart to produce the map.

| Commands | What to keep aligned |
| --- | --- |
| EDIX, MORE | Keep PL/M sources identical. Use local entry points and linker settings for each format. |
| CLS, HEXCOM | Keep console and conversion logic aligned. Relocate BDOS, FCB and DMA references in PRLs. |
| ASM80 | Keep the SET type check (DRI 02), filename checks and deferred HEX replacement aligned. Preserve MP/M module addresses, buffer sizes and relocation. |
| ED, PIP | Keep MP/M file and printer handling. The CP/M binary patches depend on fixed COM addresses. |
| STAT, SUBMIT | Keep MP/M disk reporting and command queue handling separate. |
| DUMP, VER80 | Compare output and fixes individually. The entry points and system information differ. |

DFORM and HDMAINT need direct BIOS disk services and exclusive drive
access across both consoles. They are deferred. HEXCOM covers LOAD's
HEX conversion and RDT provides debugging. CP/M boot, system generation
and batch extensions are outside the MP/M distribution.

## Two-console system

All three OS images contain `kernel/mpm.sys` as `CPM.SYS`. The supplied
`media/mpm80.cfg` sets the required 256 KiB of RAM. GENSYS builds a system
with two TMPs and two application banks in `kernel/obj/mpm/`.

The visible console uses BIOS page zero. The other console writes to an
80×25 text and attribute buffer at 0800h:0000h, followed by its VT52 state.
The buffer reuses boot memory above the floppy track buffer. Ctrl+Alt+1
and Ctrl+Alt+2 exchange the pages and restore the selected cursor.

`kernel/pcio.lib` sets the video origin to 3000h.
This leaves room between the native kernel at 2500h, the video code and
the system payload at 3B00h.

GENSYS loads the resident portions of MPMSTAT, SCHED and ABORT at
C300h–C5FFh. Together they cost each application bank 768 bytes.
MPMSTAT and SCHED also have banked portions at 8600h–98FFh in bank
zero. The system starts at 8200h. SYSTEMINIT copies the
three-byte warm-boot jump into both user banks before the CLI installs
their BDOS entry at 0005h.

Before installing IRQ0, the kernel reads BIOS INT 1Ah functions
04h and 02h. It checks the date on both sides of the time read and
retries once on failure or a date change. Only a valid 1980–2079 sample
replaces XDOS's initial day count and BCD time. Day 1 is January 1, 1978.
The build writes the TOD offset from LINK's `xdos.sym` to `kernel/layout.lib` because
MP/M publishes its data page pointer later in startup.

IRQ0 chains the PC BIOS at the original rate. The native handler counts
18 logical ticks per second, carrying the fractional PIT remainder into
the next second. STRCLK and STPCLK enable and disable delay ticks. When
IRQ0 interrupts a user bank below C200h, it saves the interrupted PC on
the 8080 stack and returns via XIDLE at C248h. A busy console can also
yield after the native write returns, when a tick is due and the caller
had interrupts enabled. The idle process uses the same XIOS entry.

XIOS polls the keyboard and signals XDOS flag 2 for seconds and flag 1
for delays before entering PDISP. The last 20 bytes of XIOS provide
temporary stack space for flag setting. MP/M's Clock process maintains
the date and sets flag 3 on minute changes for SCHED.

The SPIN test PRL runs only on a temporary disk. Each instance counts
6,553,600 iterations without system calls, checks registers and carry,
and exits through 0000h. The PCE test checks counters in both banks,
the two command prompts, and an EDIX file read back after shutdown.
It also uses MPMSTAT to verify that ABORT targets the specified console
and releases the application bank.
The clock tests boot disposable disks with PCE's RTC enabled and disabled.
They check the initial time, schedule VER80 across leap day and the 1999–2000 rollover,
and time DELAY.PRL against BIOS ticks while TOD runs on the other console.

Bank zero holds the system. Two user banks have private memory below
C200h. The native V20 handler changes the saved CS and DS on return from
CALLN. On first selection it copies the common region C200h–FFFFh.
Later switches copy only the writable ranges C300h–C6FFh, E000h–EDFFh,
F300h–F3FFh and F500h–FFFFh. These include resident process state, stacks that
overlay initialization code and the common XDOS buffer.

The layout check covers the concatenated XDOS and RESBDOS modules.
A new module checksum selects full copies automatically. Review the
linked addresses and verify that skipped pages stay identical across
bank changes before updating `COMMON_SHA`. Keep writable XIOS state
out of the skipped C2 and F4 pages. The temporary flag stack has no
live data across a bank switch.
