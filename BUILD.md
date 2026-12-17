# Building MP/M-80

Use Make, Python 3, Perl, cpmtools with LibDsk, tnylpo, the ISIS Intel tools
with PL/M-80 3.1, and the installed cpm86_asm86, cpm86_gencmd, pcdev_hexcom
and pcdev_h862bin commands. Run Make in a terminal. The ISIS setup needs
PL/M-80 on F1 (or PLM80DIR), ASM80 on F2 and LINK, LOCATE, OBJHEX and
PLM80.LIB on F3. The local MAC, RMAC and LINK executables in dev/ run
under tnylpo during the build. The development disk includes the local
`.com` tools and `.rel` libraries in `dev/`, plus the ASM80, ED, PIP and
SUBMIT PRLs. The OS disk contains the kernel and all 28 PRLs.

| Target | Result |
| --- | --- |
| `make` | Build the kernel, commands and three pairs of images in media/ |
| `make images` | Copy the images to the project root |
| `make check` | Check boot stages, PRLs, optional RSP/BRS modules and the 320K boot and write tests |
| `make test` | Launch PCE with the 320K disks |
| `make test-720` or `make test-1440` | Launch the corresponding disk pair |
| `make dist` | Package the disk pairs, launcher and kernel in disks.zip |
| `make dual` | Build the experimental two-console disk and 256 KiB PCE configuration |
| `make check-dual` | Check startup, editors, saved files, preemption, warm exits, MPMSTAT, ABORT, TOD, SCHED and delays |
| `make test-dual` | Launch the two-console system in PCE |
| `make clean` | Remove build outputs, including writable images |

Run `make -C commands/edix check` for one command. Each command owns its
Makefile, sources and bindings. The commands/ Makefile delegates to them.

The tests and launcher use pce-ibmpc with a V20 and VGA. Use the ROMs in
media/rom/ or set PCE_ROM_DIR to the ROM directory. The archive omits ROMs.
The launcher mounts writable disks. The regression uses temporary copies.

## Experimental banked system

`make dual` generates `kernel/dual.sys` and installs it as `CPM.SYS` on
`media/mpm80-dual.img`. The launcher pairs it with the 320 KiB development
disk. The dual profile uses its own `kernel/obj/dual/` output directory.
The standard distribution omits this experimental disk.

The visible console uses BIOS page zero. The other console writes to an
80×25 text and attribute buffer at 0800h:0000h, followed by its VT52 state.
The buffer reuses boot memory above the floppy track buffer. Ctrl+Alt+1
and Ctrl+Alt+2 exchange the pages and restore the selected cursor.

The dual build sets the video origin to 3000h in its generated pcio.lib.
This leaves room between the native kernel at 2500h, the video code and
the system payload at 3B00h. The single-console origin remains 2DC0h.

GENSYS loads the resident portions of MPMSTAT, SCHED and ABORT at
C300h–C5FFh. Together they cost each application bank 768 bytes.
MPMSTAT and SCHED also have banked portions at 8600h–98FFh in bank
zero. The system starts at 8200h. SYSTEMINIT copies the
three-byte warm-boot jump into both user banks before the CLI installs
their BDOS entry at 0005h.

Before installing IRQ0, the dual kernel reads BIOS INT 1Ah functions
04h and 02h. It checks the date on both sides of the time read and
retries once on failure or a date change. Only a valid 1980–2079 sample
replaces XDOS's initial day count and BCD time. Day 1 is January 1, 1978.
The dual profile takes the TOD offset from LINK's `xdos.sym` because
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
