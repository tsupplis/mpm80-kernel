"""Time unmodified MP/M commands or audit actual bank changes with PCE breakpoints."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
from statistics import median
from struct import iter_unpack, pack_into, unpack
import subprocess
import sys
import tempfile
import time

from mpm import KERNEL, ROOT, attach_roms, guest


def symbol(name, module='pcbank'):
    symbols = (KERNEL / (module + '.sym')).read_bytes().split(b'\x1a')[0].decode('ascii')
    return int(re.search(r'\b([0-9A-F]{4})\s+' + name + r'\b', symbols)[1], 16)


def common(con, segment, limit):
    base = symbol('DUALBAS')
    return con.read(f'{segment:x}:{base:x}', 0x10000 - base, limit)


def refresh_table(con):
    table = con.read(f'51:{symbol("RANGES"):x}', symbol('SPANLEN'), time.monotonic()+3)
    return [(lo, lo + words * 2) for lo, words in iter_unpack('<HH', table)]


def omitted(con):
    # The flag stack is dead by the time PDISP switches banks.
    start = symbol('DUALBAS')
    gaps = []
    for lo, hi in sorted(refresh_table(con) + [(0xf5ec, 0xf600)]):
        assert start <= lo < hi <= 0x10000, (start, lo, hi)
        gaps.append((start, lo))
        start = hi
    return gaps + [(start, 0x10000)]


def trace(con, initial, marker, limit, before_refresh=None, refresh_bytes=4090):
    # RESUME is after the last MOVSW, with DS and ES still identifying
    # the outgoing and incoming banks. No code or counters in the guest.
    refresh, resume, output = map(symbol, ('REFRESH', 'RESUME', 'VIDPUT'))
    for pc in (refresh, resume, output):
        con.send(f'bs 51:{pc:x} 1 1')
    base = symbol('DUALBAS')
    assert base == 0xe200 and sum(hi-lo for lo, hi in refresh_table(con)) == refresh_bytes
    gaps = omitted(con)
    elapsed = []
    count = 0
    start = None
    with (con.folder / 'pce.log').open('rb') as log:
        log.seek(0, 2)
        while time.monotonic() < limit:
            con.send('gb\ns cpu\ns pit')
            screen = con.frame(limit, clocks=0)
            status = log.read().split(b'-gb')[-1]
            regs = {k.decode(): int(v, 16) for k, v in
                    re.findall(rb'\b([A-Z]{2})=([0-9A-F]{4})\b', status.split(b'-s pit')[0])}
            pc = regs['IP']
            if pc == output:
                # VIDPUT stops immediately before the final prompt character.
                if (regs['CX'] & 255) == ord('>') and marker in screen and screen[:24*81].rstrip().endswith('0A'):
                    con.send('bc')
                    con.wait('0A>', at_cursor=True)
                    break
                continue
            # PC timer channel zero in mode 3 decrements twice per input
            # clock. A copy takes less than half of the 65536-clock period.
            timer = int(re.search(rb'C0: .*M=3 .*CE=([0-9A-F]{4})', status)[1], 16)
            if pc == refresh:
                assert start is None
                start = timer
                if before_refresh:
                    before_refresh(regs, common(con, regs['DS'], limit), common(con, regs['ES'], limit))
                continue
            assert pc == resume and regs['DS'] != regs['ES'], regs
            if start is not None:
                elapsed.append(((start - timer) & 0xffff) // 2)
                start = None
            count += 1
            src = common(con, regs['DS'], limit)
            dst = common(con, regs['ES'], limit)
            # Compare the complete live common region, independently of
            # the table. Also check every skipped byte against cold boot,
            # even in the full-copy build used to qualify new addresses.
            for lo, hi in [(base, 0xf5ec), (0xf600, 0x10000)]:
                region = slice(lo-base, hi-base)
                if src[region] != dst[region]:
                    bad = next(i for i in range(lo, hi) if src[i-base] != dst[i-base])
                    raise AssertionError((count, hex(bad), regs))
            for lo, hi in gaps:
                region = slice(lo-base, hi-base)
                if src[region] != initial[region]:
                    offsets = [f'{i:04X}' for i in range(lo, hi)
                               if src[i-base] != initial[i-base]]
                    raise AssertionError(f'Changed at switch {count}, DS={regs["DS"]:04X}: {offsets[:16]}')
        else:
            raise AssertionError(f'No prompt after {count} switches\n{screen}')
    assert count and bool(elapsed) == bool(symbol('FASTCOPY')), (count, len(elapsed))
    print(f'{count} changes, {len(elapsed)} refreshes', end='')
    if elapsed:
        print(f', PIT clocks min/median/max {min(elapsed)}/{median(elapsed)}/{max(elapsed)}', end='')
    print(flush=True)


def benchmark(con, marker, limit):
    # PCE takes hexadecimal counts. Sample from Return to the new prompt.
    step = 0x10000
    clocks = 0
    while time.monotonic() < limit:
        con.send(f'c {step:x}')
        clocks += step
        screen = con.frame(limit, clocks=0)
        if marker in screen and screen[:24*81].rstrip().endswith('0A>'):
            print(f'{clocks} PCE clocks (step {step})', flush=True)
            return
    raise AssertionError(f'No prompt after {clocks} clocks\n{screen}')


def fixed_image(path, block):
    """Make a DBh partition with one file using a bit in the last ALV byte."""
    sectors = 34 * 16 * 63
    mbr = bytearray(512)
    pack_into('<BBBBB3xII', mbr, 446, 0, 0, 2, 0, 0xdb, 1, sectors-1)
    mbr[510:] = b'\x55\xaa'
    label = bytearray(512)
    pack_into('<HHBBxB', label, 33, 0, 34, 16, 63, 4)
    # 4096 blocks of 4 KiB, one directory block, data after cylinder zero.
    pack_into('<HBBBHHBBHH', label, 41, 252, 5, 31, 1, 4095, 127, 0x80, 0, 0, 16)
    pack_into('<HHHH', label, 64, 16, 0, 0, 8191)
    pack_into('<H', label, 510, -sum(unpack('<256H', label)) & 0xffff)
    with path.open('wb') as image:
        image.truncate(sectors * 512)
        image.write(mbr)
        image.seek(3 * 512)
        image.write(label)
        image.seek(16 * 63 * 512)
        image.write(b'\0END     TXT\0\0\0\1' + block.to_bytes(2, 'little') + bytes(14))
        image.write(b'\xe5' * (4096-32))
        image.seek(16 * 63 * 512 + block * 4096)
        image.write(f'Block {block}\r\n'.encode().ljust(128, b'\x1a'))


def fixed_disks(con):
    def copy_bytes():
        return sum(hi-lo for lo, hi in refresh_table(con))

    assert symbol('FASTCOPY') and copy_bytes() == 4090
    # Hold one application bank while TYPE logs in both disks in the other.
    con.command('edix batch.sub')
    con.wait('Ctrl-S save')
    con.send('key +Ctrl +Alt 2 -Alt -Ctrl')
    con.wait('1A>', at_cursor=True)
    con.command('user 0')
    con.wait('User Number = 0', prompt=True)
    for drive, block in [('c', 4094), ('d', 4095)]:
        con.command(f'type {drive}:end.txt')
        screen = con.wait(f'0A>type {drive}:end.txt', prompt=True)
        assert f'Block {block}' in screen, screen
        assert copy_bytes() == 5114
    con.command('ver80')
    con.wait('TPA Size (56.2K)', prompt=True)
    con.send('key +Ctrl +Alt 1 -Alt -Ctrl')
    con.wait('Ctrl-S save')
    con.send('key +Ctrl q -Ctrl')
    con.wait('0A>', at_cursor=True)
    assert copy_bytes() == 5114
    for seg in (0x1000, 0x2000, 0x3000):
        vectors = con.read(f'{seg:x}:fb7f', 1024, time.monotonic()+3)
        assert vectors[511::512] == b'\x02\x01', (seg, vectors[511::512])
    print('PASS both fixed-drive allocation vectors survived floppy use and switching in all three banks')


def check(folder, audit, fixed, before_refresh=None, after_boot=None, extra=()):
    """Run a dedicated fixed-disk check or time the common command sequence.

    An after_boot hook returns the copy size and console for that sequence,
    or None if it performs its own checks instead.
    """
    def run(*args):
        subprocess.run(args, cwd=folder, check=True, timeout=15)

    media = ROOT / 'media'
    attach_roms(folder)
    shutil.copyfile(media / 'diskdefs', folder / 'diskdefs')
    twist = ROOT / 'tools/pack_floppy_order.py'
    run(sys.executable, twist, 'untwist', media / 'mpm80-320.img', 'raw.img')
    copy = ['cpmcp', '-T', 'raw', '-f', 'cpm86-320']
    run(*copy, 'raw.img', '0:CPM.SYS', 'boot.sys')
    kernel = (KERNEL / 'mpm.sys').read_bytes()
    assert (folder / 'boot.sys').read_bytes() == kernel
    print(f'CPM.SYS {hashlib.sha256(kernel).hexdigest()} fastcopy={symbol("FASTCOPY")}', flush=True)
    data = b''.join(f'{i:04d}'.encode() + bytes([65 + i % 26]) * 122 + b'\r\n' for i in range(41))
    (folder / 'seed.txt').write_bytes(data)
    (folder / 'batch.sub').write_bytes(b'PIP FINAL.TXT=COPY.TXT\r\nCONSOLE\r\n\x1a')
    run(*copy, 'raw.img', 'seed.txt', 'batch.sub', *extra, '0:')
    run(sys.executable, twist, 'twist', 'raw.img', 'boot.img')
    (folder / 'test.cfg').write_text((media / 'mpm80.cfg').read_text() +
                                     '\ndisk { drive=0 type="auto" file="boot.img" }\n')
    if fixed:
        with (folder / 'test.cfg').open('a') as cfg:
            for i in range(2):
                fixed_image(folder / f'hd{i}.img', 4094+i)
                cfg.write(f'disk {{ drive={128+i} type="image" file="hd{i}.img" }}\n')
    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        if fixed and after_boot is None:
            return fixed_disks(con)
        setup = after_boot(con) if after_boot else (4090, 0)
        if setup is None:
            return
        refresh_bytes, console = setup
        status = con.frame(time.monotonic()+3, clocks=0).splitlines()[24]
        assert status.rstrip().endswith(f'Console {console}'), status
        initial = common(con, 0x3000, time.monotonic()+3)
        for line, marker in [('ver80', 'TPA Size (56.2K)'), ('pip copy.txt=seed.txt', '0A>pip copy.txt=seed.txt'),
                             ('submit batch', f'Console = {console}')]:
            print(line, end='  ', flush=True)
            con.command(line)
            limit = time.monotonic() + (90 if before_refresh else 60 if audit else 30)
            if audit:
                trace(con, initial, marker, limit, before_refresh, refresh_bytes)
            else:
                benchmark(con, marker, limit)
    run(sys.executable, twist, 'untwist', 'boot.img', 'result.img')
    for name in ('seed', 'copy', 'final'):
        run(*copy, 'result.img', f'0:{name}.txt', name + '.out')
        assert (folder / (name + '.out')).read_bytes() == data, name
    print('PASS source and both 41-record copies verified after shutdown')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--trace', action='store_true', help='audit switches separately from command timing')
    mode.add_argument('--fixed', action='store_true', help='exercise both fixed-disk allocation vectors')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        check(Path(work), args.trace, args.fixed)
