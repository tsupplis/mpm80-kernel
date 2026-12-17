"""Boot the MP/M disk and verify direct startup, user areas, resident BIOS and writes."""
from contextlib import contextmanager
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KERNEL = ROOT / 'kernel'


class Console:
    """PCE monitor keyboard and VGA text memory for one disposable guest."""
    def __init__(self, process, folder):
        self.proc = process
        self.folder = folder

    def send(self, command):
        self.proc.stdin.write((command + '\n').encode())
        self.proc.stdin.flush()

    def read(self, address, size, limit, clocks=0):
        """Read guest memory, optionally advancing the machine first."""
        frame = self.folder / 'screen.bin'
        frame.unlink(missing_ok=True)
        if clocks:
            self.send(f'c {clocks}')
        self.send(f'save "{frame}" bin {address} {size:x}')
        while time.monotonic() < limit and self.proc.poll() is None:
            if frame.exists() and frame.stat().st_size == size:
                return frame.read_bytes()
            time.sleep(.002)
        raise AssertionError(f'Incomplete read of {size} bytes at {address}')

    def frame(self, limit, clocks=200000, address='b800:0'):
        data = self.read(address, 4000, limit, clocks)
        return '\n'.join(data[i:i+160:2].decode('cp437') for i in range(0, 4000, 160))

    def wait(self, marker, prompt=False, timeout=20, at_cursor=False):
        limit = time.monotonic() + timeout
        screen = ''
        while time.monotonic() < limit and self.proc.poll() is None:
            screen = self.frame(limit)
            rows = screen.splitlines()
            text = '\n'.join(rows[:24])
            found = text.rstrip().endswith(marker) if at_cursor else marker in screen
            if found and (not prompt or text.rstrip().endswith('A>')):
                return screen
        raise AssertionError(f'Waiting for {marker!r}\n{screen}')

    def command(self, line):
        for char in line:
            keyname = {'/': 'Slash', ' ': 'Space', '.': 'Period', ':': '+Shift Semicolon -Shift', '=': 'Equal'}.get(char, char)
            self.send(f'key {keyname}\nc 10000')
        self.send('key Return')



def attach_roms(folder):
    roms = Path(os.environ.get('PCE_ROM_DIR', ROOT / 'media/rom')).resolve()
    if not roms.is_dir():
        raise SystemExit('Supply the PCE ROMs in media/rom/ or set PCE_ROM_DIR')
    link = folder / 'rom'
    if link.resolve() != roms:
        link.symlink_to(roms)


@contextmanager
def guest(folder):
    with (folder / 'pce.log').open('wb') as log:
        proc = subprocess.Popen(['pce-ibmpc', '-c', 'test.cfg', '-t', 'null', '-g', 'vga'],
                                cwd=folder, stdin=subprocess.PIPE, stdout=log, stderr=log)
        console = Console(proc, folder)
        try:
            yield console
        finally:
            if proc.poll() is None:
                console.send('q')
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def check(folder):
    def run(*args):
        subprocess.run(args, cwd=folder, check=True, timeout=15)

    attach_roms(folder)
    shutil.copyfile(ROOT / 'media/diskdefs', folder / 'diskdefs')
    twist = ROOT / 'tools/pack_floppy_order.py'
    run(sys.executable, twist, 'untwist', ROOT / 'media/mpm80-320.img', 'logical.img')
    copy = ['cpmcp', '-T', 'raw', '-f', 'cpm86-320', 'logical.img']
    # On a 320 KiB disk the 64 directory entries follow one reserved track.
    # Mask attribute bits so a hidden COM file cannot pass this check.
    disk = (folder / 'logical.img').read_bytes()
    names = {bytes(c & 0x7f for c in disk[i+1:i+12])
             for i in range(4096, 6144, 32) if disk[i] < 16}
    assert b'CPM     SYS' in names and all(
        n == b'CPM     SYS' or n[8:] == b'PRL' for n in names), names
    run(*copy, '0:CPM.SYS', 'boot.sys')
    assert (folder / 'boot.sys').read_bytes() == (KERNEL / 'mpm.sys').read_bytes()
    for name in ('dir', 'user', 'console', 'pip', 'submit', 'stat', 'ver80', 'edix'):
        run(*copy, '0:' + name + '.prl', name + '.prl')
        source = ROOT / 'commands' / name / (name + '.prl')
        assert (folder / (name + '.prl')).read_bytes() == source.read_bytes(), name
    print('PASS native MP/M as CPM.SYS and eight PRL commands', flush=True)

    def boot(con):
        screen = con.wait('0A>', at_cursor=True)
        assert 'MP/M II V2.0' in screen and 'CP/M-80' not in screen, screen
        assert 'MP/M-80 II V2.0' in screen.splitlines()[24], screen
        print('PASS direct MP/M boot to 0A>', flush=True)

    (folder / 'area3.txt').write_bytes(b'User 3\r\n\x1a')
    run(*copy, 'area3.txt', '3:AREA3.TXT')
    run(sys.executable, twist, 'twist', 'logical.img', 'boot.img')
    before = (folder / 'boot.img').read_bytes()
    (folder / 'test.cfg').write_text((ROOT / 'media/mpm80.cfg').read_text() +
                                    '\ndisk { drive=0 type="auto" file="boot.img" }\n')
    with guest(folder) as con:
        def command(line, marker, prompt):
            con.command(line)
            screen = con.wait(marker, prompt=True)
            assert '\n'.join(screen.splitlines()[:24]).rstrip().endswith(prompt), screen
            print(f'PASS {line} -> {prompt}', flush=True)
            return screen

        boot(con)
        s = command('dir', 'Directory for User  0:', '0A>')
        assert 'VER80    PRL' in s and 'AREA3    TXT' not in s, s
        command('user 3', 'User Number = 3', '3A>')
        command('console', 'Console = 0', '3A>')
        s = command('dir', 'Directory for User  3:', '3A>')
        listing = s.split('Directory for User  3:')[-1]
        assert 'AREA3    TXT' in listing and 'VER80    PRL' not in listing, s
        command('user 0', 'User Number = 0', '0A>')
        report = command('ver80', 'Machine (8080)', '0A>')
        for field in ('MP/M II Version (2.0)', 'BDOS Version (3.0)', 'TPA Limit (0x98FD)'):
            assert field in report, report
        # The DPH and subsequent disk buffers are mutable. Compare only code.
        symbols = (KERNEL / 'v20bios.sym').read_bytes().split()
        code_size = int(symbols[symbols.index(b'DPH') - 1], 16) - 0xf800
        assert 51 < code_size <= 2048
        con.send(f'save "resident.bin" bin 1000:f800 {code_size:x}')
        con.wait('0A>', prompt=True)
    assert (folder / 'resident.bin').read_bytes() == (KERNEL / 'v20bios.com').read_bytes()[:code_size]
    assert (folder / 'boot.img').read_bytes() == before
    print('PASS resident CBIOS code and unchanged disk')

    # Use a second boot so the existing no-write check stays independent.
    # Distinct whole records span logical tracks and end partway into a sector.
    data = b''.join(f'{i:04d}'.encode() + bytes([65 + i % 26]) * 122 + b'\r\n'
                    for i in range(41))
    (folder / 'seed.txt').write_bytes(data)
    (folder / 'batch.sub').write_bytes(b'PIP FINAL.TXT=COPY.TXT\r\nCONSOLE\r\n\x1a')
    run(*copy, 'seed.txt', 'batch.sub', '3:')
    (folder / 'edit.txt').write_bytes(b'edit\r\n\x1a')
    run(*copy, 'edit.txt', '0:EDIT.TXT')
    run(sys.executable, twist, 'twist', 'logical.img', 'boot.img')
    with guest(folder) as con:
        boot(con)
        con.command('edix edit.txt')
        screen = con.wait('Ctrl-S save')
        assert screen.startswith('edit') and 'EDIX  EDIT.TXT' in screen, screen
        con.send('key z')
        con.wait(' *  Ctrl-S')
        con.send('key +Ctrl s -Ctrl')
        con.wait('Saved')
        con.send('key +Ctrl q -Ctrl')
        con.wait('0A>', at_cursor=True)
        con.command('user 3')
        con.wait('3A>', at_cursor=True)
        con.command('pip copy.txt=seed.txt')
        con.wait('3A>pip copy.txt=seed.txt', prompt=True)
        con.command('submit batch')
        screen = con.wait('Console = 0', prompt=True)
        assert '3A>PIP FINAL.TXT=COPY.TXT' in screen, screen
    run(sys.executable, twist, 'untwist', 'boot.img', 'result.img')
    run('cpmcp', '-T', 'raw', '-f', 'cpm86-320', 'result.img', '0:EDIT.TXT', 'edited.txt')
    assert (folder / 'edited.txt').read_bytes() == b'zedit\r\n'.ljust(128, b'\x1a')
    print('PASS EDIX edited an existing file and saved it on disk')
    for name in ('seed.txt', 'copy.txt', 'final.txt'):
        run('cpmcp', '-T', 'raw', '-f', 'cpm86-320', 'result.img', '3:' + name, 'readback')
        assert (folder / 'readback').read_bytes() == data, name
        (folder / 'readback').unlink()
    print('PASS user 3 PIP and SUBMIT, source and both copies verified after shutdown')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as work:
        check(Path(work))
