# MP/M-80 bank switching and TPA

Each application has **57,597 usable bytes** from 0100h through E1FCh.
The XBDOS jump at E1FDh ends the private part of the bank. VER80 reports
56.2K. Moving the common base from D200h to E200h adds 4,096 bytes per
application bank. The boot image remains 44,928 bytes.

## Memory ownership

[PCBANK](kernel/pcbank.a86) places bank zero in the highest 64 KiB of
conventional memory. It subtracts 1000h segment units per bank. A larger
memory configuration moves all three segments up together. The supplied
256 KiB machine has the following layout.

| Bank | Segment | Private area | Common area |
| --- | --- | --- | --- |
| 0 | 3000h | System, including XDOS and RESBDOS code at C400h–E1FFh | E200h–FFFFh |
| 1 | 2000h | Base page, TPA and XBDOS jump | E200h–FFFFh |
| 2 | 1000h | Base page, TPA and XBDOS jump | E200h–FFFFh |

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

## Linked nucleus

The old D200h–E1FFh area held 1,170 bytes of the refresh table, read-only
tables addressed through DS and code entered with the application's CS.
Moving just the writable bytes would have left those paths inaccessible.

The banked build links the XDOS objects and RBDOS.REL in one 46-page
XDOS.SPR. LINK resolves code and data separately. The resident BDOS
object contributes 1,536 bytes of instruction streams to CSEG, including
DMA helpers, multi-record I/O, CHAIN and the console routines. Its last
151 code bytes extend into common memory. The selectors, function table,
strings and live state remain accessible to the caller's DS.

| Guest addresses | Contents |
| --- | --- |
| C400–DC96 | XDOS code in bank zero, including the 80-byte patch reserve |
| DC97–E296 | RESBDOS procedures executed in bank zero after SYSIN |
| E297–EBD4 | SYSDAT pointer, DATAPG, CLI, INIT overlay, queues, tables, dispatcher stack and MXProc |
| EBD5–EBE5 | ENDP, reached when an application returns |
| EBE6–EBE9 | XBDOS entry, reached through CALL 5 |
| EBEA–EBFF | XBDOS pointer, alignment fill and the XDOS and PDISP slots at EBFAh |
| EC00–F1FF | RESBDOS header, entry stack, COM BIOS table at ED00h, disk handling, console data and patch space |
| F200–FFFF | Resident processes, XIOS, TMP data, SYSDAT and CBIOS |

CLBDOS owns the two jump slots just below the RESBDOS header. SYINIT
fills them at startup. The build checks their adjacency and the header's
alignment. GENSYS uses the linked REMFL operand at C40Ah to find
RESBDOS+9. It copies that jump to XDOS+9 and the two bank selectors
to XIOS. MP/M copies the SYSDAT pointer from C40Ch to E297h at startup.
The SYSDAT page remains at F700h.

Preserve the two startup stacks overlaid on INIT. The dispatcher stack
ends at EAEAh, while XBDOSADR occupies EBEAh. Both addresses used to be
E5EAh. Relocate them by symbol so the stack cannot overwrite XBDOS.

## Bytes copied per bank selection

A console change can trigger several bank changes. An application →
system → application round trip costs 8,180 bytes on the normal floppy path.

| Selection | Bytes copied |
| --- | ---: |
| Already active | 0 |
| Normal change before the first successful hard-disk selection | 4,090 |
| Normal change after a successful hard-disk selection | 5,114 |
| First use of either application bank | 7,680 |
| Different bank, unverified layout | 7,680 |

The PCBANK table uses word counts. The ranges include both endpoints
and round odd boundaries outwards for MOVSW.

| Guest addresses | Bytes | State retained |
| --- | ---: | --- |
| E296–E793 | 1,278 | SYSDAT pointer, DATAPG and CLI workspace |
| E85C–E8F3 | 152 | XDOS state after CLI constants through list state |
| E906–E92F | 42 | Two 20-byte startup stacks overlaid on INIT |
| E946–EA29 | 228 | Idle, queues and ATTACH |
| EA3A–EA51 | 24 | XDOS workspace |
| EA6E–EA71 | 4 | TPARAM |
| EABA–EAE9 | 48 | Dispatcher state and stack |
| EB08–EBD5 | 206 | MXProc, transfer buffer and stack |
| EBEA–EBF9 | 16 | XBDOS pointer and alignment fill |
| EC14–ECFF | 236 | Resident BDOS entry stack above the jump table |
| ED34–ED69 | 54 | MXDisk and MXList queues |
| EDAE–EDB1 | 4 | Breakpoint jump operand |
| F06C–F0B3 | 72 | BDOS state, FCB and short DMA buffer |
| F0E2–F0EB | 10 | Multi-record I/O state |
| F15E–F1AF | 82 | Console arrays and keyboard process flag |
| F200–F28B | 140 | ABORT descriptor, parameters, stack and queue |
| F300–F395 | 150 | SCHED descriptor and linked queue including message storage |
| F400–F44F | 80 | MPMSTAT descriptor and circular queue |
| F600–F7FF | 512 | TMP descriptors, system-call stacks and SYSDAT |
| F890–FB7F | 752 | Disk headers, directory, checksums, floppy allocation vectors and disk parameters |
| **Total before fixed-disk use** | **4,090** | **20 ranges** |

The two hard-disk allocation vectors occupy FB7F–FF7E. After a successful
fixed-disk selection, [PCDISK](kernel/pcdisk.a86) calls BKFIXED before
returning to the guest. PCBANK extends the last range through FF7F until
reboot. BDOS function 27 returns a pointer into this storage, so both
vectors must survive later floppy selections.

The build hashes the installed C400h–F7FFh region and the CBIOS binary.
A mismatch forces full copies from E200h and disables direct user-bank
DMA. Check all data references below E200h, the queue buffers beyond
their initialized data and the two startup stacks before accepting a new
layout. A full copy cannot protect data placed below E200h.

## Measurements

Run `make` and then `python3 tests/banks.py` from the repository root.
The benchmark uses a disposable 320 KiB boot disk, PCE V20 at 16× and
256 KiB RAM. It times Return to the next prompt in 65,536-clock steps.
PIP copies 41 records. SUBMIT copies them again and runs CONSOLE. The
test compares all three files after shutdown.

| Workload | Changes | E200h bytes copied | 7,424 B switch, clocks | D200h, 4,078 B, clocks | E200h, 4,090 B, clocks |
| --- | ---: | ---: | ---: | ---: | ---: |
| VER80 | 20 | 85,390 | 4,849,664 | 3,932,160 | 3,866,624 |
| PIP | 388 | 1,586,920 | 94,437,376 | 76,808,192 | 77,070,336 |
| SUBMIT | 510 | 2,085,900 | 124,583,936 | 101,515,264 | 101,842,944 |

Compared with D200h, PIP took four additional sampling steps and SUBMIT
took five, about 0.3% longer for each. VER80 differed by one step, too
little to infer a speedup. PIP and SUBMIT still used about 18% fewer
clocks than the 7,424-byte build. Physical V20/V30 timing remains unmeasured.

Run `python3 tests/banks.py --trace` separately. PCE breakpoints measure
refresh time in PIT channel 0 input clocks with one-clock resolution.
Median refresh time was 1,624 clocks for the 7,424-byte build, 908 for
D200h and 918 for E200h. VER80 incurred one full copy and 19 refreshes.
PIP and SUBMIT used only refreshes.

The trace checked all 918 transitions, comparing the entire common area
except the 20-byte XIOS flag stack. It also checked the 3,570 bytes
outside the table and flag stack against the initial bank zero contents.
With direct DMA disabled, the full-copy build passed the same comparisons
across 2,092 transitions (28, 880 and 1,184 respectively).

### Reproducing the checks

- `make check` exercises both consoles, scheduling, preemption and file
  writes. A 57,472-byte COM calls BDOS from E100h and returns to TMP.
  Two SPIN jobs retain different data in C3FDh–E1FCh across eight
  console changes, covering all 7,680 bytes per bank.
- `python3 tests/tpa.py` relocates the SPR independently, checks the
  GENSYS vectors and observes actual disk writes with PCE breakpoints.
  The record at E180h fits in the private bank. The one at E181h crosses
  into common memory and must use the XIOS fallback. Both records are
  compared after shutdown. The test runs on either copy mode.
- `python3 tests/banks.py --fixed` checks the last byte of each fixed-disk
  allocation vector in all three banks after subsequent floppy use.

| Tested CPM.SYS | SHA-256 |
| --- | --- |
| 7,424 B | `7cc6fb37c1a70cbd448e338eff893fa46a72c9ef5aa0b443f289d3540359b124` |
| 4,088 B | `7a14cd3cf3b77f2bd4d13bdaca1eb0f7a22d3b5f8b1c75e8402dcdbf0c941413` |
| D200h control, 4,078 B | `a4e996ccbfca669e4e9e21a2f1d81a715ef1232bd07c449421815b6285ac51e4` |
| E200h full copy | `8410d6e9db4559ae2ad480c625c456975f13614b7059fce59ac90691e4a7af1e` |
| E200h production, 4,090 B | `4a84790e14bf990ad26ee56bd41ff19fd3b2a3eb2f488455194de239e749e499` |
