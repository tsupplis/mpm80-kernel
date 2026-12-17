"""Exercise both MP/M consoles and both application banks on a disposable disk."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from mpm import ROOT, KERNEL, attach_roms, guest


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
    run(*copy, 'raw.img', '0:CPM.SYS', 'boot.sys')
    assert (folder / 'boot.sys').read_bytes() == (KERNEL / 'mpm.sys').read_bytes()
    # Use different input and output on each bank. Both files belong to
    # user 0, the initial user area on both consoles.
    for name in ('first', 'second'):
        (folder / name).write_bytes(name.encode() + b'\r\n\x1a')
        run(*copy, 'raw.img', name, '0:' + name + '.txt')
    lines = [f'row{i:02}' for i in range(32)]
    (folder / 'scroll').write_bytes(('\r\n'.join(lines) + '\r\n\x1a').encode())
    run(*copy, 'raw.img', 'scroll', '0:SCROLL.TXT')
    convert('twist', 'raw.img', 'boot.img')
    config = (media / 'mpm80.cfg').read_text()
    (folder / 'test.cfg').write_text(config + '\ndisk { drive=0 type="auto" file="boot.img" }\n')
    print('PASS banked kernel installed as CPM.SYS', flush=True)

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
        con.wait('Loading CPM.SYS')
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
        loader = next(i for i, row in enumerate(rows) if 'Loading CPM.SYS' in row)
        for n, page, start in ((0, rows, loader), (1, hidden, 0)):
            banner = [row.rstrip() for row in page[start+1:start+4]]
            assert banner == ['', 'MP/M II V2.0', 'Copyright (C) 1981, Digital Research'], (n, banner)
        print('PASS both TMP banners start in column zero after a blank line', flush=True)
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


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as work:
        check(Path(work))
