"""Verify CPU progress, switching, editor writes and both PRL exits in PCE."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from mpm import ROOT, attach_roms, guest

ITERATIONS = 100 * 65536  # SPIN counts 100 full passes through HL.


def prepare(folder):
    attach_roms(folder)
    media = ROOT / 'media'
    shutil.copyfile(media / 'diskdefs', folder / 'diskdefs')
    twist = ROOT / 'tools/pack_floppy_order.py'

    def run(*args):
        subprocess.run(args, cwd=folder, check=True, timeout=15)

    def convert(direction, src, dest):
        run(sys.executable, twist, direction, src, dest)

    copy = ['cpmcp', '-T', 'raw', '-f', 'cpm86-320']
    convert('untwist', media / 'mpm80-320.img', 'raw.img')
    run(*copy, 'raw.img', '0:CPM.SYS', 'boot.sys')
    assert (folder / 'boot.sys').read_bytes() == (ROOT / 'kernel/mpm.sys').read_bytes()
    run(*copy, 'raw.img', ROOT / 'tests/spin/spin.prl', '0:SPIN.PRL')
    run(*copy, 'raw.img', ROOT / 'tests/spin/spin.prl', '0:LONGNAME.PRL')
    # Execute from the last full COM record, then RET through the CLI stack.
    pc = 0xe100
    high = (b'\xc3' + pc.to_bytes(2, 'little')).ljust(pc - 0x100, b'\0')  # JMP pc
    code = b'\x11' + (pc+9).to_bytes(2, 'little')  # LXI D,message
    code += b'\x0e\x09\xcd\x05\x00\xc9'  # MVI C,9 / CALL 5 / RET
    high += (code + f'Running at {pc:04X}h\r\n$'.encode()).ljust(128, b'\0')
    (folder / 'high.com').write_bytes(high)
    run(*copy, 'raw.img', 'high.com', '0:HIGH.COM')
    (folder / 'demo.txt').write_bytes(b'editor\r\n\x1a')
    run(*copy, 'raw.img', 'demo.txt', '0:DEMO.TXT')
    convert('twist', 'raw.img', 'boot.img')
    cfg = (media / 'mpm80.cfg').read_text()
    (folder / 'test.cfg').write_text(cfg + '\ndisk { drive=0 type="auto" file="boot.img" }\n')

    def verify():
        convert('untwist', 'boot.img', 'result.img')
        run(*copy, 'result.img', '0:demo.txt', 'result.txt')
        assert (folder / 'result.txt').read_bytes() == b'xeditor\r\n'.ljust(128, b'\x1a')
    return verify


def check(folder):
    verify = prepare(folder)
    with guest(folder) as con:
        def select(n):
            con.send(f'key +Ctrl +Alt {n+1} -Alt -Ctrl')
            limit = time.monotonic() + 5
            for _ in range(24):
                screen = con.frame(limit)
                if screen.splitlines()[24].rstrip().endswith(f'Console {n}'):
                    return
            raise AssertionError(f'No switch to console {n} in 24 samples\n{screen}')

        def counters():
            # In the 256 KiB test machine the two user banks start at
            # 2000h (bank 1) and 1000h (bank 2). SPIN updates a private 24-bit count at 80h.
            limit = time.monotonic() + 3
            return [int.from_bytes(con.read(seg + ':80', 3, limit), 'little')
                    for seg in ('2000', '1000')]

        con.wait('0A>', at_cursor=True)
        limit = time.monotonic() + 3
        warm = con.read('3000:0', 3, limit)
        assert warm[0] == 0xc3 and warm == con.read('1000:0', 3, limit) == con.read('2000:0', 3, limit)
        print('PASS both banks have the system warm-boot vector', flush=True)
        con.command('high')
        con.wait('Running at E100h', prompt=True)
        print('PASS 57,472-byte COM called BDOS from E100h and returned to TMP', flush=True)
        # Only A: is mounted. The resident commands must work from
        # user 1 without borrowing the other application bank.
        con.command('spin')
        con.wait('SPIN running', at_cursor=True)
        select(1)
        con.wait('0A>', at_cursor=True)
        con.command('user 1')
        con.wait('1A>', at_cursor=True)
        con.command('abort spin 1')
        con.wait('Abort failed.', prompt=True)
        con.command('mpmstat')
        screen = con.wait('Allocated to SPIN', prompt=True)
        assert '[0] - SPIN' in screen and '[1] - MPMSTAT' in screen, screen
        assert screen.count('* Free *') == 1, screen
        print('PASS wrong-console ABORT left SPIN running and MPMSTAT used no bank', flush=True)
        con.command('abort spin 0')
        screen = con.wait('abort spin 0', prompt=True)
        assert 'Abort failed.' not in screen, screen
        con.command('mpmstat')
        screen = con.wait('[0] - Tmp0', prompt=True)
        assert screen.count('* Free *') == 2 and 'Allocated to SPIN' not in screen, screen
        select(0)
        screen = con.wait('0A>', at_cursor=True)
        assert 'SPIN complete' not in screen and 'SPIN damaged' not in screen, screen
        con.command('ver80')
        con.wait('TPA Limit (0xE1FD)', prompt=True)
        print('PASS cross-console ABORT freed the bank and restored the prompt', flush=True)
        select(1)
        con.command('user 0')
        con.wait('User Number = 0', prompt=True)
        # A full-length process name puts the second digit at the queue boundary.
        con.command('longname')
        con.wait('SPIN running', at_cursor=True)
        select(0)
        con.wait('0A>', at_cursor=True)
        for verb in ('abort', 'a:abort'):
            line = verb + ' longname 10'
            con.command(line, clocks=160000)
            screen = con.wait('0A>' + line, prompt=True)
            assert 'Abort failed.' in screen.rsplit('0A>' + line, 1)[1], screen
        con.command('mpmstat')
        screen = con.wait('Allocated to LONGNAME', prompt=True)
        assert '[1] - LONGNAME' in screen and screen.count('* Free *') == 1, screen
        con.command('abort longname 1', clocks=160000)
        screen = con.wait('0A>abort longname 1', prompt=True)
        assert 'Abort failed.' not in screen.rsplit('0A>abort longname 1', 1)[1], screen
        select(1)
        screen = con.wait('0A>', at_cursor=True)
        assert 'SPIN complete' not in screen, screen
        print('PASS resident and transient ABORT rejected 10 and preserved console 1', flush=True)
        select(0)
        con.command('spin')
        con.wait('SPIN running', at_cursor=True)
        a = counters()
        con.frame(time.monotonic() + 5, clocks=500000)
        b = counters()
        running = [i for i in range(2) if a[i] != b[i]]
        assert len(running) == 1, (a, b)
        first = running[0]
        print('PASS CPU-bound loop is active', flush=True)
        select(1)
        con.command('edix demo.txt')
        screen = con.wait('Ctrl-S save')
        assert screen.startswith('editor'), screen
        mid = counters()[first]
        assert b[first] < mid < ITERATIONS, mid
        con.send('key x')
        screen = con.wait(' *  Ctrl-S')
        assert screen.startswith('xeditor'), screen
        con.send('key +Ctrl s -Ctrl')
        con.wait('Saved')
        con.send('key +Ctrl q -Ctrl')
        con.wait('0A>', at_cursor=True)
        assert mid < counters()[first] < ITERATIONS
        print('PASS EDIX edited and saved while the other bank progressed', flush=True)
        con.command('spin')
        con.wait('SPIN running', at_cursor=True)
        # Cover the original C3FDh boundary up to each bank's XBDOS jump.
        pages = 30
        patterns = {'2000': bytes(range(256)) * pages, '1000': bytes(reversed(range(256))) * pages}
        for seg, data in patterns.items():
            limit = time.monotonic() + 3
            assert con.read(f'{seg}:6', 2, limit) == b'\xfd\xe1'
            (folder / 'pattern.bin').write_bytes(data)
            con.send(f'load "pattern.bin" bin {seg}:c3fd')
            assert con.read(f'{seg}:c3fd', len(data), limit) == data

        for n in (0, 1) * 4:
            select(n)
            a = counters()
            con.frame(time.monotonic() + 5, clocks=2000000)
            b = counters()
            assert all(x < y < ITERATIONS for x, y in zip(a, b)), (a, b)
        print('PASS two CPU loops advanced across eight console switches', flush=True)
        for seg, data in patterns.items():
            assert con.read(f'{seg}:c3fd', len(data), time.monotonic() + 3) == data, seg
        print('PASS both banks retained distinct data through E1FCh', flush=True)

        limit = time.monotonic() + 35
        while time.monotonic() < limit:
            screens = [con.frame(limit, clocks=3000000), con.frame(limit, clocks=0, address='800:0')]
            assert all('SPIN damaged' not in s for s in screens), screens
            if all('SPIN complete' in s and s[:-80].rstrip().endswith('0A>') for s in screens):
                break
        else:
            raise AssertionError(f'CPU loops did not both exit: {counters()}\n{screens}')
        final = counters()
        assert final == [ITERATIONS, ITERATIONS], final
        for n in (0, 1):
            select(n)
            con.command('console')
            con.wait(f'Console = {n}', prompt=True)
        print('PASS both loops finished and both prompts accepted commands', flush=True)

    verify()
    print('PASS correct EDIX file after shutdown')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as work:
        check(Path(work))
