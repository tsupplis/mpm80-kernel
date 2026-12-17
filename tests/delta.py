"""Measure word differences before PCBANK copies the common region.

Run after make. The first activation of a bank takes a full copy and bypasses
REFRESH. The temporary XIOS flag stack is dead by the time SELMEM executes.
Trial tables are workload-specific timing experiments in guest RAM.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from statistics import median
from struct import iter_unpack, pack, unpack_from
import tempfile
import time

import banks


SOURCE_SHA = '4a84790e14bf990ad26ee56bd41ff19fd3b2a3eb2f488455194de239e749e499'

# Half-open ranges covering the words observed on console 0. Keep 20 table
# entries so the timed guest pays the same loop overhead. This excludes live
# data on other paths, including parts of TMP descriptors and stacks.
TRIAL = [
    (0xe296, 0xe348), (0xe350, 0xe3ee), (0xe532, 0xe794), (0xe8e0, 0xe8f4),
    (0xe906, 0xe930), (0xe946, 0xe990), (0xea3a, 0xea52), (0xeaba, 0xeaea),
    (0xeb08, 0xebd6), (0xec90, 0xed00), (0xed34, 0xed6a), (0xf06c, 0xf0b4),
    (0xf0e2, 0xf0ec), (0xf15e, 0xf1b0), (0xf640, 0xf680), (0xf680, 0xf6c0),
    (0xf77c, 0xf78e), (0xf890, 0xf8a2), (0xf8f0, 0xf982), (0xfa70, 0xfaa0),
]

# Candidate for the duration of a banked disk call only. Include complete
# objects, independent of which offsets changed in the benchmark. Evaluated
# against the production trace, never installed as a general refresh table.
DISK = [
    (0xe296, 0xe532),  # SYSDAT pointer, version and XDOS DATAPG
    (0xe5be, 0xe5f4),  # CLI process descriptor
    (0xec14, 0xed00),  # resident BDOS entry stack
    (0xf06c, 0xf0b4),  # BDOS state, FCB and short DMA
    (0xf0e2, 0xf0ec),  # multi-record state
    (0xf600, 0xf700),  # both TMP descriptors and both system stacks
    (0xf890, 0xfb80),  # all floppy and directory state
]


def verified_kernel():
    assert banks.symbol('FASTCOPY') == 1
    kernel = (banks.KERNEL / 'mpm.sys').read_bytes()
    assert sha256(kernel).hexdigest() == SOURCE_SHA, 'Recheck the ranges and call sites for this build'
    return kernel


def install(con, size):
    verified_kernel()
    spans = banks.refresh_table(con)
    assert sum(b-a for a, b in spans) == 4090
    assert sum(b-a for a, b in TRIAL) == 2048
    if size == 2048:
        spans = TRIAL
    elif size == 5114:
        # Model the extra copy volume only. The workload still uses A:.
        spans[-1] = (spans[-1][0], 0xff80)
    else:
        # Measure the price of copying an equivalent number of words.
        # Trim only tails outside TRIAL. Leave the actual disk data intact.
        cut = 4090 - size
        for i, (a, b) in enumerate(spans[:-1]):
            keep = max([a+2] + [min(y, b) for x, y in TRIAL if x < b and y > a])
            trim = min(cut, b-keep)
            spans[i] = a, b-trim
            cut -= trim
        assert cut == 0
    assert sum(b-a for a, b in spans) == size
    table = b''.join(pack('<HH', a, (b-a)//2) for a, b in spans)
    assert len(table) == banks.symbol('SPANLEN')
    (con.folder / 'trial.bin').write_bytes(table)
    con.send(f'load "trial.bin" bin 51:{banks.symbol("RANGES"):x}')
    assert banks.refresh_table(con) == spans
    print(f'DIAGNOSTIC {size} bytes, console 0 workload only, guest RAM', flush=True)
    return size, 0


def second_console(con):
    # Run the same commands in the other bank without installing TRIAL.
    con.command('edix other.txt')
    con.wait('Ctrl-S save')
    con.send('key +Ctrl +Alt 2 -Alt -Ctrl')
    con.wait('1A>', at_cursor=True)
    con.command('user 0')
    con.wait('User Number = 0', prompt=True)
    print('Production table, console 1 with EDIX on console 0', flush=True)
    return 4090, 1


def vector_reader():
    """Keep BDOS 27 pointers through a drive change and a console change."""
    code = bytearray()

    def call(fn, de=0):
        code.extend(pack('<BHBBBH', 0x11, de, 0x0e, fn, 0xcd, 5))

    for drive, slot in [(2, 0x200), (3, 0x202)]:
        call(14, drive)
        call(27)
        code.extend(pack('<BH', 0x22, slot))  # SHLD
    call(14, 0)
    for message in (0x300, 0x305):
        for i in (0, 2):
            # LHLD pointer, sample byte 0, DAD D to reach byte 511.
            code.extend(pack('<BHBBH', 0x2a, 0x200+i, 0x7e, 0x32, 0x204+i))
            code.extend(pack('<BHBBBH', 0x11, 511, 0x19, 0x7e, 0x32, 0x205+i))
        call(9, message)
        call(1)
    code.extend(b'\xc3\0\0')
    return code.ljust(0x200, b'\0') + b'Held$Read$'


def guest_load(con, addr, data):
    (con.folder / 'probe.bin').write_bytes(data)
    con.send(f'load "probe.bin" bin {addr}')
    assert con.read(addr, len(data), time.monotonic()+3) == data


def disk_range(con, end):
    start = banks.symbol('DSKSTART')
    guest_load(con, f'51:{banks.symbol("DSKWORDS"):x}', pack('<H', (end-start)//2))
    assert banks.refresh_table(con)[-1] == (start, end)


def mount(con, size):
    """Keep the original table for the control. Trim only disk data in trials."""
    verified_kernel()
    if size != 5114:
        # Suppress the early expansion on SELDSK in this disposable guest.
        entry = f'51:{banks.symbol("BKFIXED"):x}'
        assert con.read(entry, 1, time.monotonic()+3) == b'\xe9'
        guest_load(con, entry, b'\xc3')  # native RET
        if size == 3564:
            disk_range(con, 0xf972)  # round past the end of DIRBUF
    print(f'Fixed-disk {"control" if size == 5114 else "guest RAM trial"}, {size} bytes', flush=True)
    for drive, block in [('c', 4094), ('d', 4095)]:
        con.command(f'type {drive}:end.txt')
        con.wait(f'Block {block}', prompt=True)
    assert sum(b-a for a, b in banks.refresh_table(con)) == size
    assert con.read('3000:fb7f', 1024, time.monotonic()+3)[511::512] == b'\x02\x01'
    return size, 0


def vectors(con):
    """Simulate publication at FUNC31 and FUNC27 before BDOS returns."""
    def read(addr, n):
        return con.read(addr, n, time.monotonic()+5)

    def publish(command, pc, slot, pointer, end):
        # Stop on the LHLD after XCURSELECT with the latest data in bank zero.
        # These PCs belong only to the verified image, with BNKBDOS at A100h.
        assert read(f'3000:{pc:x}', 3) == pack('<BH', 0x2a, slot)
        con.command(command)
        with (con.folder / 'pce.log').open('rb') as log:
            log.seek(0, 2)
            con.send(f'bs 3000:{pc:x} 1 1\ngb\ns cpu')
            con.frame(time.monotonic()+10, clocks=0)
            regs = log.read().upper()
            assert f'IP={pc:04X}'.encode() in regs and b'DS=3000' in regs, regs[-550:]
        assert read(f'3000:{slot:x}', 2) == pack('<H', pointer)
        disk_range(con, end)
        con.send('bc')

    second_console(con)
    mount(con, 3564)
    assert read('3000:fb61', 15) != read('2000:fb61', 15)
    publish('show c:', 0xbf21, 0xc253, 0xfb61, 0xfb80)
    screen = con.wait('0A>show c:', prompt=True)
    assert '16,376k' in screen, screen
    assert sum(b-a for a, b in banks.refresh_table(con)) == 4090
    assert read('3000:fb61', 15) == read('2000:fb61', 15)
    assert read('3000:fb7f', 1024)[511::512] == b'\x02\x01'
    assert read('2000:fb7f', 1024)[511::512] != b'\x02\x01'
    print('PASS TYPE C/D at 3564 bytes, SHOW C requested a DPB via BDOS 31 at 4090 bytes', flush=True)

    publish('alv', 0xbeeb, 0xc257, 0xfb7f, 0xff80)
    con.wait('Held')
    expected = pack('<HH', 0xfb7f, 0xfd7f)
    assert read('2000:200', 8) == expected + bytes.fromhex('80 02 80 01')
    print('PASS BDOS 27 returned both live vectors after the switch to 5114 bytes', flush=True)

    con.send('key +Ctrl +Alt 1 -Alt -Ctrl')
    con.wait('Ctrl-S save')
    con.send('key +Ctrl q -Ctrl')
    con.wait('0A>', at_cursor=True)
    con.command('era c:end.txt')
    con.wait('0A>era c:end.txt', prompt=True)
    con.command('show c:')
    screen = con.wait('0A>show c:', prompt=True)
    assert '16,380k' in screen, screen
    con.send('key +Ctrl +Alt 2 -Alt -Ctrl')
    con.wait('Held')
    con.send('key x')
    con.wait('Read')
    assert read('2000:200', 8) == expected + bytes.fromhex('80 00 80 01')
    con.send('key x')
    con.wait('0A>', at_cursor=True)
    print('PASS retained C pointer saw ERA on the other console, D remained intact')


def intervals(words):
    spans = []
    for p in sorted(words):
        if not spans or spans[-1][1] != p:
            spans.append([p, p])
        spans[-1][1] += 2
    return spans


class Changes:
    def __init__(self):
        self.base = banks.symbol('DUALBAS')
        assert self.base == 0xe200 and banks.symbol('FASTCOPY') == 1
        kernel = verified_kernel()
        table = 128 + banks.symbol('RANGES')
        self.ranges = [(a, a+2*n) for a, n in iter_unpack('<HH', kernel[table:table+banks.symbol('SPANLEN')])]
        self.sizes = defaultdict(list)
        self.hits = Counter()
        self.pending = None
        self.pairs = 0
        self.misses = Counter()
        self.outside = defaultdict(set)
        self.disk_words = {p for a, b in DISK for p in range(a, b, 2)}
        assert len(self.disk_words) * 2 == 2048

    def sample(self, regs, src, dst):
        # The 8080 SP is BP while the native service is executing.
        sp = regs['BP'] - self.base
        caller, outer = unpack_from('<HH', src, sp) if 0 <= sp <= len(src)-4 else (0, 0)
        # RESBDOS EXTBNKSWT is shared by ordinary disk calls and cleanup.
        if caller != 0xf06b:
            outer = 0
        changed = [self.base + 2*i for i, (x, y) in
                   enumerate(zip(memoryview(src).cast('H'), memoryview(dst).cast('H')))
                   if x != y and not 0xf5ec <= self.base + 2*i < 0xf600]
        self.hits.update(changed)
        self.sizes[regs['DS'], regs['ES'], caller, outer].append(2 * len(changed))
        # Stack words identify the call for this diagnostic build only.
        # EF9A follows CALL EXTBNKSWT in BANK$BDOS. The return is a tail
        # jump, so the second word names BDOSE2 or the multi-record shell.
        if self.pending is not None:
            src_seg, dst_seg = self.pending
            assert (regs['DS'], regs['ES']) == (dst_seg, src_seg)
            assert caller == 0xf06b and outer in (0xeeff, 0xdcd7), hex(outer)
            self.pairs += 1
            self.pending = None
        elif (caller, outer) == (0xf06b, 0xef9a):
            self.pending = (regs['DS'], regs['ES'])
        else:
            return
        missed = set(changed) - self.disk_words
        if missed:
            self.misses[outer] += 1
            self.outside[outer].update(missed)

    def report(self):
        print('From   To    Return  Outer   Count   Bytes min / median / max')
        for (src, dst, caller, outer), sizes in sorted(self.sizes.items()):
            print(f'{src:04X}   {dst:04X}  {caller:04X}    {outer:04X}    {len(sizes):4d}   '
                  f'{min(sizes):4} {median(sizes):6g} {max(sizes):5}')
        print('Range         Bytes  Distinct bytes   Total differing bytes')
        for a, b in self.ranges:
            counts = [self.hits[p] for p in range(a,b,2) if p in self.hits]
            print(f'{a:04X}-{b-1:04X}  {b-a:7} {2*len(counts):15} {2*sum(counts):23}')
        sizes = [size for group in self.sizes.values() for size in group]
        print(f'{len(sizes)} refreshes, mean {sum(sizes)/len(sizes):.1f} bytes, peak {max(sizes)}, '
              f'union {2*len(self.hits)} bytes in {len(intervals(self.hits))} runs')
        missed = self.hits.keys() - {p for a, b in TRIAL for p in range(a, b, 2)}
        print(f'Outside trial table: {2*len(missed)} bytes in differing words')
        if missed:
            print(' '.join(f'{a:04X}-{b-1:04X}' for a, b in intervals(missed)))
        assert self.pending is None
        print(f'{self.pairs} ordinary BDOS pairs, {len(sizes)-2*self.pairs} other refreshes')
        for pc in (0xef9a, 0xeeff, 0xdcd7):
            words = self.outside[pc]
            print(f'{pc:04X}: {self.misses[pc]} outside disk set',
                  ' '.join(f'{a:04X}-{b-1:04X}' for a, b in intervals(words)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--dual', action='store_true', help='profile production with EDIX in the other bank')
    mode.add_argument('--vectors', action='store_true', help='simulate publishing fixed vectors at BDOS 27')
    mode.add_argument('--mounted', action='store_true', help='time after logging in both fixed disks')
    mode.add_argument('--trace', action='store_true', help='validate the trial at every switch')
    mode.add_argument('--bench', action='store_true', help='time the trial')
    parser.add_argument('--bytes', type=int, help='trial payload for --trace, --bench or --mounted')
    args = parser.parse_args()
    if args.mounted:
        if args.bytes not in (None, 3564, 4090, 5114):
            parser.error('--mounted supports 3564, 4090 or 5114 bytes (default 5114)')
    elif args.bench or args.trace:
        if args.bytes not in (None, 2048, 3564, 3820, 4000, 5114):
            parser.error('use 2048 (default), 3564, 3820, 4000 or 5114 bytes')
    elif args.bytes is not None:
        parser.error('--bytes requires --bench, --trace or --mounted')
    with tempfile.TemporaryDirectory() as work:
        if args.vectors:
            (Path(work) / 'alv.com').write_bytes(vector_reader())
            banks.check(Path(work), False, True, after_boot=vectors, extra=('alv.com',))
        elif args.mounted:
            banks.check(Path(work), False, True, after_boot=lambda con: mount(con, args.bytes or 5114))
        elif args.bench or args.trace:
            banks.check(Path(work), args.trace, False, after_boot=lambda con: install(con, args.bytes or 2048))
        else:
            changes = Changes()
            banks.check(Path(work), True, False, changes.sample, second_console if args.dual else None)
            changes.report()
