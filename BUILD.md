# Building MP/M-80

Use Make, Python 3, Perl, cpmtools with LibDsk, tnylpo, the ISIS Intel tools
with PL/M-80 3.1, and the installed cpm86_asm86, cpm86_gencmd, pcdev_hexcom
and pcdev_h862bin commands. Run Make in a terminal. The ISIS setup needs
PL/M-80 on F1 (or PLM80DIR), ASM80 on F2 and LINK, LOCATE, OBJHEX and
PLM80.LIB on F3. The local MAC, RMAC and LINK executables in dev/ run
under tnylpo during the build. The development disk includes the local
`.com` tools, `.rel` libraries and `bcload` header in `dev/`, plus the
ASM80, ED, HEXCOM, PIP and SUBMIT PRLs. The OS disk contains the kernel and all 34 PRLs.

| Target | Result |
| --- | --- |
| `make` | Build the kernel, commands and three pairs of images in media/ |
| `make images` | Copy the images to the project root |
| `make check` | Check boot stages, PRLs, RSP/BRS modules, both consoles, disk writes, printing, serial transfers, preemption and scheduling |
| `make test` | Launch PCE with the 320K disks |
| `make test-720` or `make test-1440` | Launch the corresponding disk pair |
| `make dist` | Package the disk pairs, launcher and kernel in disks.zip |
| `make clean` | Remove build outputs, including writable images |

Disk B and the kernel and command builds use `dev/mac80.com` directly.
This local revision of Digital Research MAC 2.0 displays `CP/M MACRO ASSEM 2.1`.
The original double close triggered MP/M’s FCB checksum check and left
HEX output unfinished. MAC80 2.1 replaces the call at 2C8Bh with three
NOPs, keeps the final close at 2CB6h and updates the banner digit at 2CE6h.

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
| ASM80 | Keep the SET type check (DRI 02), filename checks and stale HEX removal aligned. Preserve MP/M module addresses, buffer sizes and relocation. |
| ED, PIP | Keep MP/M file and printer handling. The CP/M binary patches depend on fixed COM addresses. |
| STAT, SUBMIT | Keep MP/M disk reporting and command queue handling separate. |
| DUMP, VER80 | Compare output and fixes individually. The entry points and system information differ. |

DFORM is an MP/M PRL using the private BDOS 51 calls below. Its local
`commands/dform/boot.dat` contains the first 4,096 bytes of the 320 KiB
OS image. The build inserts this data into the reserved end of the
module before its relocation bitmap. Only the two geometry bytes vary
by target format. If the boot stages change, refresh this snapshot.
`tests/dform.py` compares the formatted images against the boot tracks
built from the current kernel sources. The command build needs no kernel
outputs or mounted source disk.

HDMAINT builds its MBR, partition boot sector and loader from the three
local A86 sources in `commands/hdmaint/`. The build verifies their sizes,
boot signatures and inclusion in the PRL. The floppy boot stages are
independent. The menu in `hdmain.plm` owns the drive selection. `part.plm`
checks partition ranges and `volume.plm` verifies sector writes before
publishing changes. `hdio.plm` handles the reservation, DMA packet and
BDOS 51 calls. `hdcon.plm` provides console output for the menu and progress
reports.

HEXCOM covers LOAD's
HEX conversion and RDT provides debugging. CP/M boot, system generation
and batch extensions are outside the MP/M distribution.

### Private MP/M drive reservation

BDOS 51 reserves a logical drive for maintenance. Pass the drive in E
(0–15 for A–P) and the operation in D (0 reserve, 1 release). A returns
00h on success or FFh on failure. The call does not probe the medium.

BDOS serializes the request with file operations through MXDisk. A
reservation fails if the drive has an open file, a BDOS 38 claim or
an existing reservation. On success BDOS clears the drive's login and
cached selection. Ordinary file access, including the owner's, then
fails with a select error. Other drives remain available. A BDOS 38
request that includes a reserved drive fails for the entire mask.

Only the owning process can release the drive. The normal file cleanup
path also releases its reservations on exit or ABORT. BDOS 39 frees
ordinary claims separately. The handlers fit in the 184-byte banked
BDOS patch area. At the end of cold start, BNKBDOSINIT clears its
first 32 bytes for the 16 owner pointers in bank zero. The resident
dispatch table uses one byte of existing alignment space.

### Private maintenance operations

The owner sets the DMA address with BDOS 26, then calls BDOS 51 with
the reserved logical drive in E and one operation below in D. The 516-byte
packet must fit entirely in the caller's TPA (start 0100h–DFF9h).
Bytes 0–2 are the ROM CL, CH and DH values. CL holds the one-based
sector and the top two cylinder bits, CH the low cylinder byte and DH
the head. Set byte 3 to zero. Bytes 4–515 hold one sector. Restore the
usual DMA address before returning to file I/O.

| D (hex) | Operation |
| --- | --- |
| 42, 52, 62 | Read one sector on 320, 720 or 1440 KiB media respectively |
| 43, 53, 63 | Write one system sector, cylinder 0, head 0, sector 1–8 |
| 45, 55, 65 | Format one head with E5h fill, passing sector 1 |
| 70 | Query boot class on a reserved fixed disk. A returns D1h for floppy boot or D2h for fixed boot. |
| 71 | Get fixed-disk maximum CL, CH, DH in bytes 4–6 |
| 72, 73 | Read or write one fixed-disk sector by ROM CHS |
| 74 | Validate the fixed-disk partition and label without mounting |

A = 00h means success. FFh indicates a rejected request. Fixed-disk
errors and blocked fixed-disk writes return 01h. Floppy I/O errors
return the ROM status. Floppy writes and formats exclude the boot unit.
Fixed-disk writes require a floppy boot and can change the partition
table. Check the target and geometry before issuing a write.

BDOS holds MXDisk through the synchronous XIOS and CBIOS call. The
dispatcher accepts service 26 only with bank-zero code and data.
PCBANK resolves the caller's packet without selecting a new bank.
PCDISK derives the ROM unit from E alone and restores the diskette
parameter vector after floppy I/O. PCHDISK handles fixed media.
This is a private OS contract for cooperating programs. MP/M has no
hardware isolation between applications and the kernel.

`tests/dual.py` assembles `tests/drive.asm` with the local MAC80 and
runs it on disposable media. It checks contention, release on exit
and ABORT, packet bounds, boot protection and the exact disk contents
after sector writes and formatting on all three floppy profiles.

## Two-console system

All three OS images contain `kernel/mpm.sys` as `CPM.SYS`. The supplied
`media/mpm80.cfg` sets the required 256 KiB of RAM. GENSYS builds a system
with two TMPs and two application banks in `kernel/obj/mpm/`.

The visible console uses BIOS page zero. The other console writes to an
80×25 text and attribute buffer at 0800h:0000h, followed by its VT52 state.
The buffer reuses boot memory above the floppy track buffer. Ctrl+Alt+1
and Ctrl+Alt+2 exchange the pages and restore the selected cursor.

### Printer and serial interfaces

GENSYS configures one list device. PRINTER validates the selection
against the count at SYSDAT+197. BDOS 5 retains MP/M list ownership and
returns 00h on success or FFh on failure in A and L. A busy device gets
up to 18 attempts with a one-tick XDOS delay on busy. SPOOL.PRL detaches
and holds an application bank during the job. STOPSPLR requests a single
XDOS abort. Repeating the request before dispatch can stack multiple
termination addresses on the same process.

BDOS 3 and 4 retain MP/M raw console semantics. Private BDOS 52 routes
through the XIOS and CBIOS vectors without taking the disk mutex.

| D | E | Result |
| --- | --- | --- |
| 0 | Ignored | READER returns HL = 00xxh for a byte, 0100h for empty or FFFFh on error |
| 1 | Byte to send | PUNCH returns A = L = 0 for sent, 1 for busy or FFh on error |
| 2 | List number | LISTST returns A = L = FFh for ready or 0 otherwise |

The entry and retry code use the existing RESBDOS patch area. The PC
driver looks up LPT1 and COM1 in the BIOS data area and sets COM1 to
9600 8N1 once at boot. Serial calls are nonblocking. PIP yields through
XDOS between polls. During RDR transfers, the standard console status
call (BDOS 11) lets MP/M handle Ctrl-C and confirm an abort. Applications
coordinate access to the shared port.

`python3 tests/ports.py` runs the configured PCE parallel file and serial
pseudo-terminal in a disposable directory. It checks print ownership,
cancellation, byte streams and the saved input file, then reboots without
ports and checks that a failed receive preserves the file.

### Native modules

The shared floppy loader enters at 0051:2500h with DL=0 (A:). After
`dskini`, `mpm80.a86` passes the saved DL to `dskboot` in `pcdisk.a86`.
It maps installed floppies directly and puts units 80h and 81h after the
floppies, using the same count as SELDSK. Startup stores the one-based
system drive at SYSDAT+123. Unsupported units retain the GENSYS setting.
RESBDOS uses the system drive for directory initialization and both TMPs
start there in user 0. SYSDAT+196 retains the GENSYS temporary-file drive.

`tests/mpm.py` supplies alternate DL values at kernel entry in PCE. It
checks both prompts and reads distinct files from the selected hard disks.
This tests the kernel handoff independently of any hard disk bootstrap.
`tests/hdmaint.py` creates a partition on a disposable disk, copies
`CPM.SYS` and commands with PIP, then boots through the installed MBR
without a floppy or register overrides. It checks both consoles at
`0C>`, runs VER80 and verifies that HDMAINT cannot modify the disk.

Each module is assembled separately.
`kernel/pcio.lib` declares their origins and three-byte jump slots in
the same native code segment. The build rejects overlapping H86 ranges.

| Offset | Module | Responsibility | Calls into |
| --- | --- | --- | --- |
| 0900h | lineedit.a86 | Per-console editing and recall | pcvideo |
| 0E00h | pcbank.a86 | Active bank, common copies, DMA translation | — |
| 1000h | pcclock.a86 | RTC, IRQ0 frame and tick accounting | pcbank |
| 1400h | pcdisk.a86 | Boot unit mapping, selection, record I/O, maintenance dispatch and floppy formatting | pcbank, pchdisk |
| 1C00h | pchdisk.a86 | Fixed disk labels, geometry and sector I/O | — |
| 2500h | mpm80.a86 | Startup, service dispatch and saved CALLN frame | pcbank, pcclock, pcdisk, lineedit, pcports, pcvideo |
| 2800h | pcports.a86 | LPT1 status and output, COM1 setup and byte I/O | — |
| 3000h | pcvideo.a86 | Display and keyboard | — |

Leave space below 2500h for the native stack. The GENSYS payload starts
at 3B00h. The installer copies it into bank zero before enabling disk I/O.

`kernel/map80.lib` defines guest addresses. The build also reads
`dualbas` from it for both GENSYS memory descriptors and independently
checks the generated layout. `kernel/svc80.lib` defines CALLN service
numbers and register contracts. TMP waits for keys through MP/M and
calls the CBIOS EDITLN entry once per key. Only the CBIOS and XIOS
issue CALLN.

GENSYS installs the entire XIOS in its reserved jump table page at F500h.
Resident and banked BDOS both use `xiostb` from `map80.lib`. The resident
portions of ABORT, SCHED and MPMSTAT occupy F200h–F4FFh. MPMSTAT and
SCHED also have banked portions at 8800h–9AFFh in bank zero. The system
starts at 8400h. LINK combines the XDOS objects and the resident BDOS
object (`RBDOS.REL`) in a single 46-page `XDOS.SPR` at C400h. Keep
CLBDOS immediately before RBDOS. Its last six bytes at EBFAh hold
the XDOS and PDISP jumps immediately below the EC00h resident header.
GENSYS reads the relocated JMP at XDOS+9 to find the header's +9 vector,
then installs that vector at XDOS+9 and copies the two bank selectors
into XIOS. The unbanked GENSYS path still loads separate SPR files.

The first 30 pages occupy C400h–E1FFh only in bank zero.
While a user data bank is selected, code in these pages must fetch its
data from common storage or the selected application. Keep CLI constants
and XDOS runtime state above E1FFh. At startup, MP/M copies the SYSDAT
pointer that GENSYS wrote at C40Ch (`bootdat`) into common storage
(`sysdat`). Both point at F700h. SYSTEMINIT copies the three-byte warm-boot
jump into both user banks before CLI installs their BDOS entry at 0005h.

With two TMPs, two user segments and system-call stacks enabled, GENSYS
places the two 64-byte TMP descriptor slots at F600h and F640h. The
64-byte system-call stacks grow down from F700h and F6C0h. RESBDOS
reads their initial pointers from SYSDAT. The TMPs still use their own
stacks in bank zero's console data. Sharing this page frees 256 bytes
in each TPA. Other configurations retain separate page allocations.

Before installing IRQ0, the kernel reads BIOS INT 1Ah functions
04h and 02h. It checks the date on both sides of the time read and
retries once on failure or a date change. Only a valid 1980–2079 sample
replaces XDOS's initial day count and BCD time. Day 1 is January 1, 1978.
The build writes the TOD offset from LINK's `xdos.sym` to `kernel/layout.lib` because
MP/M publishes its data page pointer later in startup.

IRQ0 chains the PC BIOS at the original rate. The native handler counts
18 logical ticks per second, carrying the fractional PIT remainder into
the next second. STRCLK and STPCLK enable and disable delay ticks. When
IRQ0 interrupts an application below E200h, it saves the interrupted PC on
the 8080 stack and enters system code through the CBIOS before calling
XIDLE at F548h. Checking the interrupted CS protects XDOS code at the
same offsets in bank zero. A busy console can also
yield after the native write returns, when a tick is due and the caller
had interrupts enabled. The CBIOS uses service 23 to offer its final
RET to XIDLE. Service 4 always resumes after CALLN. The idle process
uses the same XIOS entry.

XIOS polls the keyboard and signals XDOS flag 2 for seconds and flag 1
for delays before entering PDISP. The last 20 bytes of XIOS provide
temporary stack space for flag setting. MP/M's Clock process maintains
the date and sets flag 3 on minute changes for SCHED.

The SPIN test PRL runs only on a temporary disk. Each instance counts
6,553,600 iterations without system calls, checks registers and carry,
and exits through 0000h. The PCE test checks counters in both banks,
the two command prompts, and an EDIX file read back after shutdown.
While both loops run, the test checks that distinct patterns in the last
7,680 bytes of each TPA survive eight console switches. A 57,472-byte
COM calls BDOS from E100h and exits via the CLI return address.
It also uses MPMSTAT to verify that ABORT targets the specified console
and releases the application bank.
The clock tests boot disposable disks with PCE's RTC enabled and disabled.
They check the initial time, schedule VER80 across leap day and the 1999–2000 rollover,
and time DELAY.PRL against BIOS ticks while TOD runs on the other console.

### Bank selection

The V20 fetches 8080 instructions through CS and accesses data and the
8080 stack through DS. SELMEM changes DS. XBDOS enters system code
through XIOS and the CBIOS using service 24. Only a call from an
application needs a return through service 25, which sets CS to the
current DS. A new application starts through the same return entry.
The native dispatcher owns the saved CALLN frame. PCBANK supplies the
segments. See [the layout and transitions](BANKS.md).

On first selection PCBANK copies E200h–FFFFh. Subsequent bank changes
copy 4,090 bytes in 20 ranges. Once SELDSK accepts a fixed disk,
PCDISK calls BKFIXED. PCBANK then copies 5,114 bytes
per change through the next reboot so both hard-disk allocation vectors
remain visible. Selecting the current bank copies nothing.

The layout check compares the XDOS, RESBDOS and CBIOS symbols used by
the bank copy ranges. A changed storage location selects full 7,680-byte
copies. Review new writable data, queue storage and live stacks when
changing the kernel. See [the copy ranges and measurements](BANKS.md) and run
`python3 tests/banks.py --trace` to compare both banks at actual transitions.
Keep writable XIOS state out of the skipped F5 page. The temporary
flag stack has no live data across a bank switch.

### Disk transfers between banks

While RESBDOS holds MXDisk, banked BDOS uses the existing GETMEMSEG
and RLRADR entries to look up the caller's bank. It passes the bank in
A to XIOS READ and WRITE, preserving the record in BDE and write type
in C. Zero requests the usual bank selection. The private CBIOS entries
in `map80.lib` follow both hard disk allocation vectors. They pass the
bank in B and the CBIOS directory buffer address in HL to native
services 21 and 22.

With the verified layout, the native handler can keep execution in
bank zero and copy a 128-byte record directly to or from a previously
selected application bank. The entire record must lie below E200h.
The directory buffer stays in bank zero. A layout mismatch, an unknown
bank or any other common or crossing buffer returns FFh before device
access. Only then does XIOS select the caller, use the public BIOS and
reselect the system. Status 0 or 1 completes the request, including
disk errors. The next request chooses its own DMA segment.

Run `python3 tests/tpa.py` after building. It checks the installed
nucleus against LINK's relocation bitmap and GENSYS vectors, then writes
records from E180h and E181h in a disposable guest. The latter crosses
into common memory by one byte and must always use the XIOS fallback.
The test checks the transfer paths and both records after shutdown.
