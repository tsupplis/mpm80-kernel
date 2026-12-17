"""Exercise both MP/M consoles and both application banks on a disposable disk."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from mpm import ROOT, KERNEL, attach_roms, enter_kernel, fixed_image, guest


def check(folder):
    def run(*args):
        subprocess.run(args, cwd=folder, check=True, timeout=15)

    def convert(direction, src, dest):
        run(sys.executable, ROOT / 'tools/pack_floppy_order.py', direction, src, dest)

    media = ROOT / 'media'
    attach_roms(folder)
    shutil.copyfile(media / 'diskdefs', folder / 'diskdefs')
    convert('untwist', media / 'mpm80-320.img', 'raw.img')
    copy = ['cpmcp', '-T', 'raw', '-f', 'cpm86-320']
    run(*copy, 'raw.img', '0:MPM.SYS', 'boot.sys')
    assert (folder / 'boot.sys').read_bytes() == (KERNEL / 'mpm.sys').read_bytes()
    # Use different input and output on each bank. Both files belong to
    # user 0, the initial user area on both consoles.
    for name in ('first', 'second'):
        (folder / name).write_bytes(name.encode() + b'\r\n\x1a')
        run(*copy, 'raw.img', name, '0:' + name + '.txt')
    # Separate COMs keep both RDT sessions open in different banks.
    for n in (0, 1):
        (folder / 'step.com').write_bytes(bytes([0x3e, 0x2a + n, 0xc9]))  # MVI A,n / RET
        run(*copy, 'raw.img', 'step.com', f'0:step{n}.com')
    lines = [f'row{i:02}' for i in range(32)]
    (folder / 'scroll').write_bytes(('\r\n'.join(lines) + '\r\n\x1a').encode())
    run(*copy, 'raw.img', 'scroll', '0:SCROLL.TXT')
    convert('twist', 'raw.img', 'boot.img')
    shutil.copyfile(folder / 'boot.img', folder / 'work.img')
    config = (media / 'mpm80.cfg').read_text()
    (folder / 'test.cfg').write_text(config + '\ndisk { drive=0 type="auto" file="boot.img" }\n')
    print('PASS banked kernel installed as MPM.SYS', flush=True)

    with guest(folder) as con:
        def select(n):
            con.send(f'key +Ctrl +Alt {n+1} -Alt -Ctrl')
            screen = con.wait(f'Console {n}')
            assert screen.splitlines()[24].rstrip().endswith(f'Console {n}'), screen

        def command(line, result, prompt):
            con.command(line)
            screen = con.wait(result, prompt=True)
            assert '\n'.join(screen.splitlines()[:24]).rstrip().endswith(prompt), screen
            return screen

        def report(n):
            screen = command('ver80', 'TPA Size (56.2K)', '0A>')
            assert 'TPA Limit (0xE1FD)' in screen and 'Machine (8080)' in screen, screen
            print(f'PASS console {n} has a 56.2K TPA', flush=True)

        def editor_state():
            # Freeze guest time while comparing text, attributes, and the
            # BIOS data area's page-zero cursor position and shape.
            limit = time.monotonic() + 5
            return (con.read('b800:0', 4000, limit), con.read('40:50', 2, limit),
                    con.read('40:60', 2, limit))

        def edit(name, key):
            con.command('edix ' + name + '.txt')
            screen = con.wait('Ctrl-S save')
            assert screen.startswith(name) and f'EDIX  {name.upper()}.TXT' in screen, screen
            con.send('key ' + key)
            screen = con.wait(' *  Ctrl-S')
            assert screen.startswith(key + name), screen
            print(f'PASS unsaved edit in {name}.txt', flush=True)
            return editor_state()

        def resume(n, text, saved):
            select(n)
            screen = con.wait(' *  Ctrl-S')
            assert screen.startswith(text), screen
            assert editor_state() == saved, screen
            con.send('key +Ctrl s -Ctrl')
            con.wait('Saved')
            con.send('key +Ctrl q -Ctrl')
            con.wait('0A>', at_cursor=True)
            print(f'PASS console {n} resumed, saved and exited EDIX', flush=True)

        # Sample page zero through both TMP sign-ons. Waiting for the first
        # prompt alone can miss console 1 briefly appearing on the display.
        con.wait('Loading MPM.SYS')
        limit = time.monotonic() + 20
        while time.monotonic() < limit:
            screen = con.frame(limit, clocks=20000)
            rows = screen.splitlines()
            assert 'Console 1' not in rows[24] and '1A>' not in screen, screen
            assert screen.count('0A>') <= 1, screen
            if 'Console 0' in rows[24] and ''.join(rows[:24]).rstrip().endswith('0A>'):
                hidden = con.frame(limit, clocks=0, address='800:0').splitlines()
                if 'Console 1' in hidden[24] and ''.join(hidden[:24]).rstrip().endswith('0A>'):
                    break
        else:
            raise AssertionError(f'Both consoles did not start\n{screen}')
        print('PASS console 0 stayed visible through both sign-ons', flush=True)
        # TMP prints CR, LF, LF from the loader's final column on console 0
        # and from the home position on console 1.
        loader = next(i for i, row in enumerate(rows) if 'Loading MPM.SYS' in row)
        for n, page, start in ((0, rows, loader), (1, hidden, 0)):
            banner = [row.rstrip() for row in page[start+1:start+4]]
            assert banner == ['', 'MP/M II V2.0', 'Copyright (C) 1981, Digital Research'], (n, banner)
        print('PASS both TMP banners start in column zero after a blank line', flush=True)
        for n in (0, 1):
            select(n)
            con.command(f'rdt step{n}.com')
            screen = con.wait('-', at_cursor=True)
            assert '0180 0100' in screen, screen
        for n, op in ((1, 'g100,102'), (0, 't1')):
            select(n)
            con.command(op)
            con.wait('*0102')
            con.wait('-', at_cursor=True)
            con.command('x')
            screen = con.wait('-', at_cursor=True)
            state = screen.rsplit('-x', 1)[-1]
            assert f'A={0x2a+n:02X}' in state and 'P=0102' in state and 'RET' in state, screen
            con.command('g0')
            con.wait('0A>', at_cursor=True)
        print('PASS RDT stepped and stopped at a breakpoint in separate banks', flush=True)

        # The ROM returns the same scan for Alt+2 and Ctrl+Alt+2.
        # Neither Alt+2 nor the old Alt+F2 binding should leave console 0.
        con.send('key +Alt 2 -Alt')
        con.send('key +Alt F2 -Alt')
        command('console', 'Console = 0', '0A>')
        print('PASS Alt+2 and Alt+F2 leave console 0 active', flush=True)
        report(0)
        first = edit('first', 'x')
        select(1)
        con.wait('0A>', at_cursor=True)
        command('console', 'Console = 1', '0A>')
        command('user 1', 'User Number = 1', '1A>')
        command('help80 pip', 'PIP COPY.TXT=SEED.TXT', '1A>')
        print('PASS HELP80 in user 1 with EDIX active on console 0', flush=True)
        command('user 0', 'User Number = 0', '0A>')
        report(1)
        # Keep EDIX visible while PIP fills and scrolls the other page.
        con.command('pip con:=scroll.txt')
        select(0)
        limit = time.monotonic() + 20
        while time.monotonic() < limit:
            hidden = con.frame(limit, address='800:0').splitlines()
            assert editor_state() == first, 'Background output changed EDIX or its cursor'
            if hidden[21].rstrip() == lines[-1] and hidden[23].rstrip() == '0A>':
                break
        else:
            raise AssertionError(f'PIP did not finish in the background\n{hidden}')
        assert [row.rstrip() for row in hidden[:22]] == lines[-22:], hidden
        select(1)
        screen = con.wait('0A>', at_cursor=True)
        assert screen.splitlines() == hidden, screen
        print('PASS background scrolling preserved EDIX and its cursor', flush=True)
        second = edit('second', 'y')
        resume(0, 'xfirst', first)
        resume(1, 'ysecond', second)
        command('pip copy.txt=second.txt', 'pip copy.txt=second.txt', '0A>')
        # Both consoles are in user 0. Keep the source open in ED while
        # the other console attempts to erase and reopen it.
        con.command('ed copy.txt a:')
        con.wait(': *', at_cursor=True)
        select(0)
        command('era copy.txt', 'Not erased: COPY    .TXT Currently Opened', '0A>')
        screen = command('ed copy.txt', 'File Currently Open', '0A>')
        report = screen.split('0A>ed copy.txt')[-1]
        assert 'Bdos Function: 15' in report and 'Bdos Function: 22' not in report, screen
        select(1)
        con.wait(': *', at_cursor=True)
        con.command('e')
        con.wait('0A>', at_cursor=True)

    convert('untwist', 'boot.img', 'result.img')
    for name, text in [('first', b'xfirst'), ('second', b'ysecond'), ('copy', b'ysecond')]:
        run(*copy, 'result.img', '0:' + name + '.txt', name + '.out')
        assert (folder / (name + '.out')).read_bytes() == (text + b'\r\n').ljust(128, b'\x1a')
        print(f'PASS verified {name}.txt after shutdown')
    run(*copy, 'result.img', '0:copy.bak', 'copy.bak')
    assert (folder / 'copy.bak').read_bytes() == (folder / 'second.out').read_bytes()
    print('PASS ED retained its file across conflicting ERA and ED requests and saved a backup')

    # Use a fresh guest for competing drive requests. Keep the fixture off
    # the production media and compare the entire target after shutdown.
    shutil.copyfile(ROOT / 'tests/drive.asm', folder / 'drive.asm')
    run('tnylpo', '-n', ROOT / 'dev/mac80.com', 'drive', '$sz')
    run('pcdev_hexcom', 'drive')
    run(*copy, 'raw.img', 'drive.com', '0:DRIVE.COM')
    convert('twist', 'raw.img', 'boot.img')
    with (folder / 'test.cfg').open('a') as cfg:
        cfg.write('disk { drive=1 type="auto" file="work.img" }\n')
    before = (folder / 'work.img').read_bytes()
    with guest(folder) as con:
        check_drives(con)
    assert (folder / 'work.img').read_bytes() == before
    print('PASS maintenance target unchanged after conflicting requests', flush=True)
    check_maintenance(folder)


def check_maintenance(folder):
    """Run real BDOS 51 calls. Only the test COM's private input is supplied by PCE."""
    floppy = folder / 'work.img'
    fixed = folder / 'fixed.img'
    fixed_image(fixed, 4094)
    with (folder / 'test.cfg').open('a') as cfg:
        cfg.write('disk { drive=128 type="image" file="fixed.img" }\n')
    disks = [folder / 'boot.img', floppy, fixed]
    pattern = bytes(range(256)) * 2
    banks = {'1000', '2000'}

    def start(n, drive='A'):
        con.send(f'key +Ctrl +Alt {n+1} -Alt -Ctrl')
        con.wait(f'Console {n}')
        con.wait(f'0{drive}>', at_cursor=True)
        con.command('a:drive')
        con.wait('Drive test>', at_cursor=True)
        limit = time.monotonic() + 2
        if n == 0:
            first, = [b for b in banks if con.read(f'{b}:805', 2, limit) == b'\x12\xab']
            return first
        other, = banks - {owner}
        assert con.read(f'{other}:805', 2, limit) == b'\x12\xab'
        return other

    def request(unit, op, sector=1, track=0, head=0, data=bytes(512),
                address=0x1000, result=0):
        limit = time.monotonic() + 5
        packet = bytes([sector, track, head, 0]) + data
        # Keep even deliberately invalid DMA addresses out of the monitor writes.
        (folder / 'packet.bin').write_bytes(packet)
        con.send(f'load "packet.bin" bin {bank}:1000')
        (folder / 'request.bin').write_bytes(address.to_bytes(2, 'little') +
                                             bytes([unit, op, 0xfe]))
        con.send(f'load "request.bin" bin {bank}:800')
        assert con.read(f'{bank}:804', 1, limit) == b'\xfe'
        con.send('key x')
        while True:
            code = con.read(f'{bank}:804', 1, limit, clocks=200000)[0]
            if code != 0xfe:
                break
        assert code == result, (bank, unit, hex(op), hex(code), hex(result))
        con.wait('Drive test>', at_cursor=True, timeout=5)
        returned = con.read(f'{bank}:1000', 516, limit)
        if result:
            assert returned == packet
        return returned[4:]

    def check_contention():
        nonlocal bank
        request(1, 0, result=255)
        request(1, 0x42, address=0x80, result=255)
        request(1, 0x42, address=0xdffa, result=255)
        request(1, 0x72, result=255)
        bank = start(1)
        request(1, 0x42, result=255)
        request(1, 0x43, data=pattern, result=255)
        request(2, 0x70, result=255)
        request(2, 0)
        request(2, 0x70, result=0xd1)
        request(2, 0x42, result=255)
        assert request(2, 0x71)[:3] == bytes([63, 33, 15])
        assert request(2, 0x72) == expected[2][:512]
        request(2, 0x74)
        request(2, 0x73, 8, data=pattern)
        assert request(2, 0x72, 8) == pattern
        expected[2][7*512:8*512] = pattern
        request(2, 1)
        request(2, 0x72, result=255)
        print('PASS owner-only maintenance across two banks, fixed geometry, label and sector I/O', flush=True)

        con.send('key +Ctrl +Alt 1 -Alt -Ctrl')
        con.wait('Console 0')
        bank = owner

    def check_floppy(profile, spt):
        original = con.read('0:78', 4, time.monotonic() + 2)
        request(1, profile+3, 9, data=pattern, result=255)
        request(1, profile+3, 1, head=1, data=pattern, result=255)
        request(1, profile+2, spt+1, result=255)
        request(1, profile+3, 2, data=pattern)
        assert request(1, profile+2, 2) == pattern
        expected[1][512:1024] = pattern
        request(1, profile+5, track=3, head=1)
        assert request(1, profile+2, spt, track=3, head=1) == b'\xe5' * 512
        expected[1][7*spt*512:8*spt*512] = b'\xe5' * (spt*512)
        request(1, 1)
        assert con.read('0:78', 4, time.monotonic() + 2) == original

    for size, profile, spt in ((320, 0x40, 8), (720, 0x50, 9), (1440, 0x60, 18)):
        if size != 320:
            shutil.copyfile(ROOT / f'media/mpm80-{size}.img', floppy)
        with floppy.open('r+b') as out:
            out.seek(7*spt*512)
            out.write(b'\x96' * (spt*512))
        expected = [bytearray(path.read_bytes()) for path in disks]
        with guest(folder) as con:
            con.wait('0A>', at_cursor=True)
            bank = owner = start(0)
            request(1, profile+2, result=255)
            request(1, 0)
            assert request(1, profile+2) == expected[1][:512]
            if size == 320:
                check_contention()
            check_floppy(profile, spt)
            request(0, 0)
            request(0, profile+3, data=pattern, result=255)
            request(0, profile+5, result=255)
            request(0, 1)
        for path, image in zip(disks, expected):
            assert path.read_bytes() == image, path
        print(f'PASS {size} KiB format, system-sector writes, boot protection and exact A/B/C images', flush=True)

    with guest(folder) as con:
        enter_kernel(con, 0x80)
        con.wait('0C>', at_cursor=True)
        bank = start(0, 'C')
        request(2, 0)
        request(2, 0x70, result=0xd2)
        assert request(2, 0x72) == expected[2][:512]
        request(2, 0x73, 8, data=bytes(512), result=1)
        request(2, 1)
    assert fixed.read_bytes() == expected[2]
    print('PASS simulated fixed boot allows inspection and blocks HDMAINT writes', flush=True)


def check_drives(con):
    def select(n):
        con.send(f'key +Ctrl +Alt {n+1} -Alt -Ctrl')
        con.wait(f'Console {n}')

    def start():
        con.command('drive b:second.txt')
        con.wait('Drive test>', at_cursor=True)

    def request(key, expected='OK'):
        con.send('key ' + key)
        reply = f'Drive test>{key} {expected}'
        con.wait(reply.ljust(80) + '\nDrive test>', at_cursor=True, timeout=5)

    def quit_program():
        con.send('key q')
        con.wait('0A>', at_cursor=True)

    def read_target():
        con.command('type b:second.txt')
        screen = con.wait('0A>', at_cursor=True)
        assert [line.rstrip() for line in screen.splitlines()[:24] if line.strip()][-3:] == [
            '0A>type b:second.txt', 'second', '0A>'], screen

    con.wait('0A>', at_cursor=True)
    start()
    request('i', 'Denied')
    request('o')
    select(1)
    con.wait('0A>', at_cursor=True)
    start()
    request('r', 'Denied')
    select(0)
    request('c')
    request('a')
    select(1)
    request('r', 'Denied')
    quit_program()
    read_target()
    print('PASS open file and shared BDOS 38 claim both prevent reservation', flush=True)

    select(0)
    request('f')
    request('r')
    select(1)
    con.command('dform b: [q]')
    con.wait('Erase 320K floppy B: (Y/N)?', at_cursor=True)
    con.send('key y')
    con.wait('Drive busy. No changes made.', prompt=True)
    # The owner's return address must survive the other PRL's exit on
    # the adjacent CLI startup stack. Exercise it before loading DRIVE again.
    select(0)
    request('u')
    request('r')
    select(1)
    print('PASS DFORM refused a busy drive and the owner resumed after PRL exit', flush=True)
    start()
    for key in ('r', 'u', 'a', 'm'):
        request(key, 'Denied')
    quit_program()
    con.command('type b:second.txt')
    con.wait('Bdos Err On B: Select', prompt=True)
    con.command('pip b:copy.txt=second.txt')
    con.wait('INVALID DISK SELECT - B:COPY.TXT', prompt=True)
    con.command('ver80')
    con.wait('TPA Size (56.2K)', prompt=True)
    select(0)
    request('u')
    select(1)
    read_target()
    print('PASS owner-only release, B: excluded and A: usable during maintenance', flush=True)

    select(0)
    request('r')
    quit_program()
    start()
    request('r')
    select(1)
    con.command('abort drive 0')
    screen = con.wait('0A>abort drive 0', prompt=True)
    assert 'Abort failed.' not in screen, screen
    select(0)
    con.wait('0A>', at_cursor=True)
    select(1)
    read_target()
    print('PASS both normal exit and cross-console ABORT release B:', flush=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as work:
        check(Path(work))
