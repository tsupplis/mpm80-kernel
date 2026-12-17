# MP/M-80 bank switching and TPA

Each application has **53,501 bytes** from 0100h through D1FCh, followed
by the XBDOS jump at D1FDh. Moving the common base from C400h to D200h
adds 3,584 bytes per bank. VER80 reports 52.2K. The boot image remains
44,928 bytes.

## Memory ownership

[PCBANK](kernel/pcbank.a86) places bank zero in the highest 64 KiB of
conventional memory. It subtracts 1000h segment units per bank. A larger
memory configuration moves all three segments up together. The supplied
256 KiB machine has the following layout.

| Bank | Segment | Private area | Common area |
| --- | --- | --- | --- |
| 0 | 3000h | System, including the first 14 pages of XDOS at C400h–D1FFh | D200h–FFFFh |
| 1 | 2000h | Base page, TPA and XBDOS jump | D200h–FFFFh |
| 2 | 1000h | Base page, TPA and XBDOS jump | D200h–FFFFh |

An application runs with CS and DS set to its bank. The system can
execute XDOS from bank zero while accessing that same application's
data and 8080 stack. Only DS changes at SELMEM. Changing the instruction
segment alone copies no memory.

| Path | Instruction segment and return |
| --- | --- |
| New application | XDOS CREATE puts the XIOS return entry before the initial PC on the startup stack. The first dispatch sets CS to the selected DS. |
| Application calls XBDOS | RESBDOS calls XIOS SYSIN. The CBIOS selects bank zero and adds a return to the application on the caller's stack. |
| Nested system call | CS already names bank zero. The original return path stays intact. |
| IRQ0 during application code | The handler saves the interrupted PC. The CBIOS enters system code for XIDLE and restores application CS on resumption. |
| Console write with a tick due | A user DS allows a yield. CS determines whether the CBIOS must switch instruction segments first. |

GENSYS places the three resident processes above RESBDOS. XDOS and
RESBDOS stay adjacent. The linker places CLI and other executable
routines below D200h and keeps CLI constants and live state common.
Startup copies the original two-byte SYSDAT pointer at C40Ch to DE64h.
The SYSDAT page remains at F700h. The XDOS patch reserve shrinks from
128 to 80 bytes to keep the module within 34 pages.

## Bytes copied per bank selection

A console change can trigger several bank changes. An application →
system → application round trip costs 8,156 bytes on the normal floppy path.

| Selection | Bytes copied |
| --- | ---: |
| Already active | 0 |
| Normal change before the first successful hard-disk selection | 4,078 |
| Normal change after a successful hard-disk selection | 5,102 |
| First use of either application bank | 11,776 |
| Different bank, unverified layout | 11,776 |

The PCBANK table uses word counts. The ranges below include both endpoints.

| Guest addresses | Bytes | State retained |
| --- | ---: | --- |
| D270–D297 | 40 | Two 20-byte startup stacks overlaid on INIT |
| DD96–E35F | 1,482 | MXProc, transfer buffer, system data and CLI workspace |
| E42A–E5F9 | 464 | XDOS state after the CLI constants and below the dispatch vectors |
| E614–E6FF | 236 | Resident BDOS entry stack above the jump table |
| E734–E769 | 54 | MXDisk and MXList queues |
| E7AE–E7B1 | 4 | Breakpoint jump operand, rounded outwards |
| EA6C–EAB3 | 72 | BDOS state, FCB and short DMA buffer |
| EB18–EB21 | 10 | Multi-record I/O state |
| F15E–F1AF | 82 | Console arrays and keyboard process flag |
| F200–F28B | 140 | ABORT descriptor, parameters, stack and queue |
| F300–F395 | 150 | SCHED descriptor and linked queue including message storage |
| F400–F44F | 80 | MPMSTAT descriptor and circular queue |
| F600–F7FF | 512 | TMP descriptors, system-call stacks and SYSDAT |
| F890–FB7F | 752 | Disk headers, directory, checksums, floppy allocation vectors and disk parameters |
| **Total before fixed-disk use** | **4,078** | **14 ranges** |

The two hard-disk allocation vectors occupy FB7F–FF7E. After a successful
fixed-disk selection, [PCDISK](kernel/pcdisk.a86) calls BKFIXED before
returning to the guest. PCBANK extends the last range through FF7F until
reboot. BDOS function 27 returns a pointer into this storage, so both
vectors must survive later floppy selections.

The build hashes the installed C400h–F7FFh region, including the private
XDOS prefix, and the CBIOS binary. A mismatch forces full copies from
D200h and disables direct user-bank DMA. Review all data references below
D200h, the queue buffers beyond their initialized data and the two stacks
that overlay INIT before accepting a new layout.

## Measurements

Run `make` and then `python3 tests/banks.py` from the repository root.
The benchmark uses a disposable 320 KiB boot disk, PCE V20 at 16× and
256 KiB RAM. It times Return to the next prompt in 65,536-clock steps.
PIP copies 41 records. SUBMIT copies them again and runs CONSOLE. The
test compares all three files after shutdown.

| Workload | Bank changes | Current bytes copied | 7,424 B switch, clocks | 4,088 B switch, clocks | 4,078 B switch, clocks |
| --- | ---: | ---: | ---: | ---: | ---: |
| VER80 | 20 | 89,258 | 4,849,664 | 3,932,160 | 3,932,160 |
| PIP | 388 | 1,582,264 | 94,437,376 | 76,611,584 | 76,808,192 |
| SUBMIT | 510 | 2,079,780 | 124,583,936 | 101,187,584 | 101,449,728 |

The larger TPA cost three sampling steps on PIP and four on SUBMIT,
about 0.3% in these runs. Both used about 19% fewer clocks than the
7,424-byte build. Physical V20/V30 timing remains unmeasured.

Run `python3 tests/banks.py --trace` separately. PCE breakpoints measure
the refresh loop in PIT channel 0 input clocks, with one-clock resolution.
VER80 incurred one full copy and 19 refreshes. PIP and SUBMIT used only
refreshes. The median refresh fell from 1,624 clocks to 908 with the
4,088-byte table and stayed at 908 with the larger TPA.

At each change, the trace compares the full outgoing and incoming common
areas except the 20-byte temporary XIOS flag stack. It also checks the
7,678 bytes outside the refresh table and flag stack against bank zero
after boot. Run `python3 tests/banks.py --fixed` to check the last byte
of each hard-disk allocation vector in all three banks after floppy use.

[The switching test](tests/slice.py) loads a 53,376-byte COM that calls
BDOS from D100h. It also fills C3FDh–D1FCh in both SPIN jobs with distinct
patterns and checks all 3,584 bytes in each bank after eight console
changes. Both the verified and forced full-copy builds passed these checks.

| Tested CPM.SYS | SHA-256 |
| --- | --- |
| 7,424 B | `7cc6fb37c1a70cbd448e338eff893fa46a72c9ef5aa0b443f289d3540359b124` |
| 4,088 B | `7a14cd3cf3b77f2bd4d13bdaca1eb0f7a22d3b5f8b1c75e8402dcdbf0c941413` |
| 4,078 B | `1d504e6c3b0135013605274fb34dfa069cd20646c072f0af534c2a0e4205d2fc` |
| Forced full copy | `d168fecca60ed7060df48930973c178c1c5123a287844f522314579837f3a42a` |

## E200h placement experiment

The production image still boots at **52.2K**. The E200h guest reached
**56.2K** in each application bank with the same 44,928-byte image size.
The experiment changes RAM at the loader handoff. It leaves the build,
the hash gate and the boot disk's CPM.SYS intact.

| Per bank or actual change | Production D200h | Diagnostic E200h |
| --- | ---: | ---: |
| Usable bytes from 0100h | 53,501 | 57,597 |
| XBDOS jump | D1FDh | E1FDh |
| Normal refresh | 4,078 B in 14 ranges | 4,090 B in 20 ranges |
| After fixed-disk selection | 5,102 B | 5,114 B |
| First use | 11,776 B | 7,680 B |
| Median refresh, PIT input clocks | 908 | 918 |

### Placement and interfaces

The reclaimed pages contain 1,170 bytes from the old refresh table.
Simply moving those bytes would strand tables read through the active
DS and code reached with the application's CS. Keep ENDP and XBDOS
common, including the path into SYSIN. Once SYSIN selects bank zero,
the processor can fetch the remaining system instructions there while
using the caller's data and stack.

| Guest addresses | Proposed contents |
| --- | --- |
| C400–DC96 | XDOS code in bank zero |
| DC97–E296 | 1,536 bytes of RESBDOS procedures in bank zero. The last 151 bytes extend into common memory. |
| E297–EBD4 | SYSDAT pointer, DATAPG, CLI, INIT overlay, queues, tables, dispatcher stack and MXProc |
| EBD5–EBFF | ENDP, XBDOS, its pointer and the six dispatch bytes at EBFAh |
| EC00–F1FF | RESBDOS entry vectors, entry stack, COM BIOS table at ED00h, disk handling, console data and patch space |
| F200–FFFF | Existing resident processes, XIOS, TMP data, SYSDAT and CBIOS |

The RESBDOS code comes from EAE2–EB17 (DMA helpers), EB21–EC72
(multi-record I/O and CHAIN) and ECA3–F11A (FUNC1 through LDACOLUMN).
Keep the function selectors, strings and mutable data in the common
part of the same object. Preserve the two 20-byte startup stacks over
INIT. The dispatcher stack ends at EAEAh, while XBDOSADR moves to EBEAh.
Both originally had the value E5EAh. Treating them as one symbol caused
the first probe to push return addresses onto XBDOS.

### Reproduction and measurements

After `make` and `make -C tests/spin check`, run
`python3 tests/tpa.py` for the map. The script checks the installed
modules against their SPR relocation records and the layout hashes.
Of 1,459 relocation words, 1,169 change target. The guest modes below
also verify the loaded bytes before and after applying the map.

| Option | Observed result |
| --- | --- |
| `--probe` | 10 checks. A 57,472-byte COM called BDOS from E100h and returned. Both banks retained distinct patterns through E1FCh across eight console changes. |
| `--dual` | 15 checks. Both banners began in column zero, both consoles reported 56.2K and concurrent edits persisted. |
| `--clock` | 10 checks, including scheduled VER80 and rollover with and without the RTC. |
| `--fixed` | Both allocation vectors survived in all three banks after subsequent floppy use. |
| `--bench`, `--trace` | Both 41-record copies matched the source after shutdown in each run. The trace checked all 918 bank changes. |

Both runs used the 256 KiB PCE setup above and CPM.SYS
`a4e996ccbfca669e4e9e21a2f1d81a715ef1232bd07c449421815b6285ac51e4`.
The D200h control used `tests/banks.py` on that same build. Command
timing and breakpoint tracing ran separately.

| Workload | Changes | D200h PCE clocks | E200h PCE clocks |
| --- | ---: | ---: | ---: |
| VER80 | 20 | 3,932,160 | 3,866,624 |
| PIP | 388 | 76,808,192 | 77,070,336 |
| SUBMIT | 510 | 101,515,264 | 101,777,408 |

VER80 differed by one sampling step. PIP and SUBMIT each took four
extra steps, about 0.3%. The 4 KiB normal refresh budget has six bytes
left. Fixed disks still require another 1,024 bytes.

### Proposed source implementation

Keep the XDOS and RESBDOS sources and object files separate. Link them
into one 46-page banked SPR so LINK can resolve both CSEG and DSEG.
Place XDOSIF before CLBDOS and RESBDOS last. Reserve the dispatch slots
immediately below the page-aligned RESBDOS header. Keep the existing
RESBDOS calls through those slots. Appending `,resbdos` to the current
LINK command increases its argument from 119 to 127 characters. Check
the CP/M command tail before relying on that invocation. A shorter
object name would leave room for the leading space and terminator.

For the banked link, expose the RESBDOS header's +9 vector through the
XDOS +9 slot at link time. GENSYS can then locate the header, publish
its page, copy its +9 vector into REMFL and its +12/+15 vectors into
XIOS. Preserve the XDOS +12 SYSDAT pointer, +14 procedure table and
the separate unbanked load path. No new runtime bank calls are needed.

This experiment does not validate a new LINK or GENSYS output. First
verify that output with full copies and direct DMA disabled. Check
symbol placement, preemption, the DMA boundary and the full regression
before qualifying a new fast-copy table and hash. The diagnostic's
address fixups apply only to the measured build.
