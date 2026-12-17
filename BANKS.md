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

At startup, RESBDOS passes the configured breakpoint RST number in C.
PCBANK copies the three-byte jumps at 0000h and at RST × 8 from bank
zero to each user bank once. RDT uses the latter jump to reach the
handler registered for its bank. Switches leave page zero alone.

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
| EBD5–EBE5 | ENDP termination entry and padding before XBDOS |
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

Each CLI startup stack has 20 bytes. On a normal PRL return, ENDP jumps
to XBDOS with function 143. The nested buffer flush uses 18 bytes at
peak. Saving registers and calling XBDOS here used 28 bytes, corrupting
the adjacent caller's return address. `tests/dual.py` resumes the owner
of B: immediately after DFORM exits on the other console.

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

The build checks selected XDOS, RESBDOS and CBIOS addresses against the
copy ranges. A mismatch forces full copies from E200h and disables direct
user-bank DMA. New data can occupy a skipped range without moving those
symbols. Check all data references below E200h, the queue buffers beyond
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
clocks than the 7,424-byte build.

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

### Diagnostic results for smaller copies

[delta.py](tests/delta.py) runs against the last E200h checksum listed
below. Trials change only disposable guest RAM. Production still copies
4,090 or 5,114 bytes and has a 56.2K TPA.

Run `python3 tests/delta.py` to compare source and destination words
immediately before each normal refresh. Use `--dual` to repeat on console
1 with EDIX open on console 0. A differing word counts as two bytes. This
measures divergence between banks. It cannot identify every read or write.

| Console | Refreshes | Mean differing bytes | Peak | Ordinary BDOS round trips |
| --- | ---: | ---: | ---: | ---: |
| 0 | 917 | 22.5 | 676 | 444 |
| 1 | 918 | 22.9 | 674 | 444 |

Two 2,048-byte proposals failed different checks.

- A table fitted to console 0 reduced PIP and SUBMIT clocks by about 14%.
  Console 1 exposed 20 bytes in differing words outside that table in
  TMP descriptors and system stacks. Use `--bench` for timing and
  `--trace` for the separate console 0 audit.
- A set of whole objects for banked BDOS calls missed changes on 213 of
  444 entries and zero of 444 returns on each console. These included
  dispatcher, queue and SUBMIT state. The profiler uses return addresses
  only to classify this build. Production must not infer ownership from
  caller addresses.

### Keeping disk state in bank zero

The narrower experiment uses the same 41-record workload on A after
TYPE reads both C and D. The fixed disks each contain one file using a
block in the last byte of its allocation vector. Timings use the same
65,536-clock steps as above. All source and output files matched at shutdown.

| Normal bytes | Last disk data copied | PIP clocks | SUBMIT clocks | Fewer clocks vs control |
| ---: | --- | ---: | ---: | ---: |
| 5,114 | Both fixed-disk allocation vectors, production | 82,706,432 | 109,248,512 | — |
| 4,090 | Through the disk parameter blocks | 77,135,872 | 101,908,480 | 6.7% |
| 3,564 | Through the directory buffer | 74,317,824 | 98,172,928 | 10.1% |

Run `python3 tests/delta.py --mounted` for the control. Add
`--bytes 4090` or `--bytes 3564` for the trials. The trials suppress
BKFIXED on drive selection. The shorter one also ends the disk range at
F971h. Word alignment includes the first byte of the next object at both
F971h and FB7Fh. These figures measure subsequent floppy work after
fixed-disk login. They exclude the cost of a new publication interface.

Run `python3 tests/delta.py --vectors` to exercise a possible policy.
The test starts at 3,564 bytes and uses a debugger stop in bank zero
before each pointer is returned. It expands the range to 4,090 when
SHOW requests a DPB via BDOS 31, then to 5,114 when a COM requests a
fixed-disk allocation vector via BDOS 27. The COM retains both pointers
after selecting A. ERA on the other console frees the last allocated
block on C. The COM sees that change and the last block on D stays allocated.

The architectural candidate is a BDOS notification through XIOS before
publishing a disk pointer. The platform owns the ranges. Once expanded,
keep them coherent across both consoles until reboot. A fixed-disk vector
request must also work as the first request. Check that order, drive
changes, error paths and direct BIOS clients before changing production.

Changing command interfaces alone removes no copies. XDOS and TMP still
use their descriptors, stacks and queues with the active bank selected.
For scale, `--bench --bytes 4000`, `3820` and `3564` trim equivalent
volumes from unused tails on the console 0 workload while keeping disk
data intact. Saving the 90 bytes of DPBs alone yielded under 1%. Adding
the 180 bytes of floppy vectors yielded about 2% in total. Including
256 bytes of checksums brought this to 3.7% against 4,090 bytes.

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
| E200h user 0 and system drive startup, 4,090 B | `1ad68043e6ec129f94e23885e21219050338c9ea70f46d1cd99bbe5248c67d36` |
| E200h hard disk boot unit mapping, 4,090 B | `b9d9d6645fdae0d1d9c90348ff7ba25773b524864612a19c23ae18ad960f11d5` |
| E200h drive reservations, 4,090 B | `4f8a2c8f0b407aa795df12c841ccfbe54c5f7f839492d3683740b8571e8538f9` |
| E200h protected disk maintenance, 4,090 B | `6935dff4843bd139b716ba5c8103e19c7a9b04880fac6bba36596eb2a75e65b0` |
| E200h PRL exit stack fix, 4,090 B | `703473ef2f067f9de121697bf3c58024c634448f04d065bf11159f4cee218d93` |
| E200h fixed-disk boot class query, 4,090 B | `3140a10dd7b7bd745976ce309d0203978116e337c4c53010898cfe34ad1bc327` |
| E200h printer and serial services, 4,090 B | `cfb70ba523ecdc291808fa0162f358f8419a3ff5d5c14c1246039b58ba8f351e` |
