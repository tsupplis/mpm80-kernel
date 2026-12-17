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
