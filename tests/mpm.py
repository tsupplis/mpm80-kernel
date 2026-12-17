"""Boot the MP/M disk and verify direct startup, user areas, resident BIOS and writes."""
from contextlib import contextmanager
import os
import shutil
from struct import pack_into, unpack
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

    def command(self, line, clocks=10000):
        for char in line:
            keyname = {'/': 'Slash', ' ': 'Space', ',': 'Comma', '.': 'Period', ':': '+Shift Semicolon -Shift',
                       '[': 'LeftBracket', ']': 'RightBracket', '=': 'Equal', '$': '+Shift 4 -Shift', '*': '+Shift 8 -Shift'}.get(char, char)
            self.send(f'key {keyname}\nc {clocks}')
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


def enter_kernel(con, unit):
    """Simulate the loader's boot unit at the verified kernel entry."""
    con.send('bs 51:2500 1 1\ngb\ns cpu')
    con.frame(time.monotonic() + 10, clocks=0)
    status = (con.folder / 'pce.log').read_bytes().split(b'-s cpu')[-1]
    assert b'CS=0051  IP=2500' in status and b'DX=0000' in status, status[-500:]
    con.send(f'r dx {unit:x}\nbc')


def check_boot_unit(folder, unit, drive, block=None):
    prompt = f'0{drive}>'
    with guest(folder) as con:
        enter_kernel(con, unit)
        con.wait(prompt, at_cursor=True)
        limit = time.monotonic() + 3
        assert con.read('3000:f77b', 1, limit) == bytes([ord(drive) - ord('A') + 1])
        assert con.read('3000:f7c4', 1, limit) == b'\x01'  # temp drive A:
        con.send('key +Ctrl +Alt 2 -Alt -Ctrl')
        con.wait('Console 1')
        con.wait(prompt, at_cursor=True)
        if block is not None:
            # Load TYPE from A: and read the unqualified file on the selected disk.
            con.command('a:type end.txt')
            con.wait(f'Block {block}')
            con.wait(prompt, at_cursor=True)
        print(f'PASS simulated kernel entry DL={unit:02X}h, both TMPs at {prompt}, temp on A:', flush=True)


def check(folder):
    def run(*args):
        subprocess.run(args, cwd=folder, check=True, timeout=15)

    attach_roms(folder)
    shutil.copyfile(ROOT / 'media/diskdefs', folder / 'diskdefs')
    twist = ROOT / 'tools/pack_floppy_order.py'
    run(sys.executable, twist, 'untwist', ROOT / 'media/mpm80-320.img', 'logical.img')
    copy = ['cpmcp', '-T', 'raw', '-f', 'cpm86-320', 'logical.img']

    def verify_disk(image, files):
        # Mask the attribute bits so hidden files are checked too.
        disk = (folder / image).read_bytes()
        names = {bytes(c & 0x7f for c in disk[i+1:i+12])
                 for i in range(4096, 6144, 32) if disk[i] < 16}
        expected = {f'{stem:8}{ext:3}'.upper().encode()
                    for stem, _, ext in (name.partition('.') for name in files)}
        assert names == expected, (names - expected, expected - names)
        for name, source in files.items():
            run('cpmcp', '-T', 'raw', '-f', 'cpm86-320', image, '0:' + name, name)
            assert (folder / name).read_bytes() == source.read_bytes(), name

    def commands(names):
        return {n + '.prl': ROOT / 'commands' / n / (n + '.prl') for n in names.split()}

    os_files = commands('abort asm80 cls console dform dir dskreset dump ed edix era eraq hdmaint help80 hexcom more mpmstat '
                        'pip printer prlcom rdt ren sched sdir set show spool stat stopsplr '
                        'submit tod type user ver80')
    os_files['cpm.sys'] = KERNEL / 'mpm.sys'
    verify_disk('logical.img', os_files)
    print('PASS native MP/M as CPM.SYS and 34 PRL commands', flush=True)

    run(sys.executable, twist, 'untwist', ROOT / 'media/mpm80-320-dev.img', 'dev.img')
    dev_files = commands('asm80 ed hexcom pip submit')
    for name in ('bascom.com baslib.rel bcload brun.com lib80.com link80.com mac80.com mbasic80.com '
                 'msl80.com mslib80.com msm80.com obasic.com obslib.rel rmac80.com sid80.com').split():
        dev_files[name] = ROOT / 'dev' / name
    verify_disk('dev.img', dev_files)
    print('PASS development disk with five PRLs, 12 COM tools, two libraries and BCLOAD', flush=True)

    def boot(con):
        screen = con.wait('0A>', at_cursor=True)
        assert 'MP/M II V2.0' in screen and 'CP/M-80' not in screen, screen
        assert 'MP/M-80 II V2.0' in screen.splitlines()[24], screen
        print('PASS direct MP/M boot to 0A>', flush=True)

    (folder / 'area3.txt').write_bytes(b'User 3\r\n\x1a')
    for area in (3, 10, 15):
        run(*copy, 'area3.txt', f'{area}:AREA{area}.TXT')
    run(*copy, 'area3.txt', '0:KEEP.BAK')
    run(*copy, 'area3.txt', '0:KEEP.$$$')
    run(sys.executable, twist, 'twist', 'logical.img', 'boot.img')
    before = (folder / 'boot.img').read_bytes()
    tools = ROOT / 'media/mpm80-320-dev.img'
    shutil.copyfile(tools, folder / 'tools.img')
    config = (ROOT / 'media/mpm80.cfg').read_text() + (
        '\ndisk { drive=0 type="auto" file="boot.img" }\n'
        'disk { drive=1 type="auto" file="tools.img" readonly=%d }\n')
    (folder / 'test.cfg').write_text(config % 1)
    with guest(folder) as con:
        def command(line, marker, prompt):
            con.command(line)
            screen = con.wait(marker, prompt=True)
            assert '\n'.join(screen.splitlines()[:24]).rstrip().endswith(prompt), screen
            print(f'PASS {line} -> {prompt}', flush=True)
            return screen

        boot(con)
        con.command('help80')
        screen = con.wait('MP/M-80 II   Command help', prompt=True)
        topics = [name[:-4] for name in os_files if name.endswith('.prl')]
        menu = screen.split('Command help')[-1].split('Type HELP80')[0].split()
        assert all(menu.count(topic.upper()) == 1 for topic in topics), screen
        for topic in topics + ['pi', 'ed other', 'stopsplrx']:
            line = 'help80 ' + topic
            con.command(line)
            screen = con.wait('0A>' + line, prompt=True)
            reply = screen.split('0A>' + line)[-1].split('0A>')[0].strip()
            if topic in topics:
                assert reply.split()[0] == topic.upper() and '\n' in reply, screen
            else:
                assert reply.startswith('Unknown topic.'), screen
        print('PASS HELP80 index, all 34 command topics and invalid requests', flush=True)
        s = command('dir', 'Directory for User  0:', '0A>')
        listing = s.split('Directory for User  0:')[-1]
        assert 'TYPE     PRL' in listing and 'System Files Exist' in listing, s
        for name in ('VER80    PRL', 'ED       PRL', 'EDIX     PRL', 'AREA3    TXT'):
            assert name not in listing, s
        for area in (10, 15, 20, 100):
            line = f'dir *.txt [g{area}]'
            con.command(line)
            reply = con.wait('0A>' + line, prompt=True).rsplit('0A>' + line, 1)[1]
            if area <= 15:
                assert f'AREA{area}   TXT' in reply, reply
            else:
                assert 'Invalid user number' in reply and 'Directory for User' not in reply, reply
        print('PASS DIR accepts 10 and 15 and rejects 20 and 100 without listing files', flush=True)
        line = 'sdir *.txt [short user=all]'
        con.command(line)
        screen = con.wait('AREA15   TXT', prompt=True)
        listing = ' '.join(screen.rsplit('0A>' + line, 1)[-1].split())
        for area in (3, 10, 15):
            assert f'User {area} A: AREA{area} TXT' in listing, listing
            assert listing.count(f'AREA{area} TXT') == 1, listing
        print('PASS SDIR SHORT lists each file only under its own user', flush=True)
        con.command('show a: [users]')
        screen = con.wait('0A>show a: [users]', prompt=True)
        reply = screen.rsplit('0A>show a: [users]', 1)[1]
        assert 'Active Files: 0 3 10 15 0A>' in ' '.join(reply.split()), reply
        print('PASS SHOW lists all populated user areas including 15', flush=True)
        command('user 10', 'User Number = 10', '10A>')
        command('user 15', 'User Number = 15', '15A>')
        command('user 100', 'Invalid user number, ignored', '15A>')
        command('user', '15A>user', '15A>')
        command('user 3 extra', 'User Number = 3', '3A>')
        command('user 0', 'User Number = 0', '0A>')
        command('user 3', '0A>user 3', '3A>')
        command('console', 'Console = 0', '3A>')
        s = command('dir', 'Directory for User  3:', '3A>')
        listing = s.split('Directory for User  3:')[-1]
        assert 'AREA3    TXT' in listing and 'TYPE     PRL' not in listing, s
        command('ed', 'Filename Required', '3A>')
        con.command('edix area3.txt')
        screen = con.wait('Ctrl-S save')
        assert screen.startswith('User 3') and 'EDIX  AREA3.TXT' in screen, screen
        con.send('key +Ctrl q -Ctrl')
        con.wait('3A>', at_cursor=True)
        print('PASS EDIX opened the file in user 3', flush=True)
        con.command('b:')
        con.wait('3B>', at_cursor=True)
        con.command('ver80')
        con.wait('TPA Size (56.2K)')
        con.wait('3B>', at_cursor=True)
        con.command('b:ver80')
        con.wait('VER80?')
        con.wait('3B>', at_cursor=True)
        print('PASS user 3 finds VER80 on the system drive unless a drive is specified', flush=True)
        con.command('a:')
        con.wait('3A>', at_cursor=True)
        command('user 0', 'User Number = 0', '0A>')
        # A drive by itself parses successfully but has a blank filename.
        # Run the target afterwards and verify the whole disk at shutdown.
        con.command('ren a:=ver80.prl')
        screen = con.wait('0A>ren a:=ver80.prl', prompt=True)
        assert 'Not renamed: Invalid File' in screen, screen
        print('PASS REN rejects a drive-only destination', flush=True)
        # A bad ED argument must leave the entire disk unchanged, including
        # the two names ED normally deletes when preparing its work file.
        for arg in ('keep.bak', 'keep.$$$', '*.txt', 'keep.txt other.txt', 'a:'):
            line = 'ed ' + arg
            con.command(line)
            screen = con.wait('0A>' + line, prompt=True)
            expected = 'Filename Required' if arg == 'a:' else 'Invalid File Name'
            assert expected in screen.split('0A>' + line)[-1], screen
        print('PASS ED rejects reserved names, wildcard, extra filename and missing name', flush=True)
        command('pip b:copy.txt=keep.bak', 'ERROR - MAKE FILE NONRECOVERABLE - B:COPY.$$$', '0A>')
        report = command('ver80', 'Machine (8080)', '0A>')
        for field in ('MP/M II Version (2.0)', 'BDOS Version (3.0)', 'TPA Limit (0xE1FD)',
                      'TPA Size (56.2K)'):
            assert field in report, report
        # Compare both code regions around the mutable disk structures.
        symbols = (KERNEL / 'v20bios.sym').read_bytes().split()
        bios = (KERNEL / 'v20bios.com').read_bytes()
        def offset(name):
            return int(symbols[symbols.index(name) - 1], 16) - 0xf800

        assert 51 < offset(b'DPH') < offset(b'HDALV')
        assert offset(b'HDALV') + 1024 <= offset(b'BIOSINI') < len(bios) <= 2048
        for start, end in ((0, offset(b'DPH')), (offset(b'BIOSINI'), len(bios))):
            assert con.read(f'1000:{0xf800 + start:x}', end - start,
                            time.monotonic() + 3) == bios[start:end]
    assert (folder / 'boot.img').read_bytes() == before
    assert (folder / 'tools.img').read_bytes() == tools.read_bytes()
    print('PASS resident CBIOS code, read-only error recovery and unchanged disks')

    # Exercise other loader units at kernel entry. The shared floppy loader
    # still supplies A: and neither boot stage is replaced in these tests.
    check_boot_unit(folder, 1, 'B')
    for i in range(2):
        fixed_image(folder / f'hd{i}.img', 4094+i)
    fixed = (ROOT / 'media/mpm80.cfg').read_text() + (
        '\ndisk { drive=0 type="auto" file="boot.img" }\n'
        'disk { drive=128 type="image" file="hd0.img" }\n'
        'disk { drive=129 type="image" file="hd1.img" }\n')
    (folder / 'test.cfg').write_text(fixed)
    check_boot_unit(folder, 0x80, 'C', 4094)
    check_boot_unit(folder, 0x81, 'D', 4095)
    check_boot_unit(folder, 0x82, 'A')  # unsupported unit retains GENSYS setting
    (folder / 'test.cfg').write_text(fixed.replace('floppy_disk_drives = 2', 'floppy_disk_drives = 1'))
    check_boot_unit(folder, 0x80, 'B', 4094)

    # Use a second boot so the existing no-write check stays independent.
    # Distinct whole records span logical tracks and end partway into a sector.
    data = b''.join(f'{i:04d}'.encode() + bytes([65 + i % 26]) * 122 + b'\r\n'
                    for i in range(41))
    (folder / 'seed.txt').write_bytes(data)
    (folder / 'batch.sub').write_bytes(b'PIP FINAL.TXT=COPY.TXT\r\nCONSOLE\r\n\x1a')
    run(*copy, 'seed.txt', 'batch.sub', '3:')
    (folder / 'edit.txt').write_bytes(b'edit\r\n\x1a')
    run(*copy, 'edit.txt', '0:EDIT.TXT')
    (folder / 'demo.asm').write_bytes(b'\tORG\t100H\r\nLABEL:\tMVI\tA,42\r\n\tRET\r\n\tEND\r\n\x1a')
    run(*copy, 'demo.asm', '0:DEMO.ASM')
    run(*copy, 'demo.asm', '0:OMIT.ASM')
    run(sys.executable, twist, 'twist', 'logical.img', 'boot.img')
    (folder / 'test.cfg').write_text(config % 0)
    with guest(folder) as con:
        boot(con)
        con.command('b:mbasic80')
        con.wait('Ok', at_cursor=True)
        con.command('print 81/9')
        con.wait('print 81/9')
        screen = con.wait('Ok', at_cursor=True)
        assert ' 9 ' in screen.split('print 81/9', 1)[1], screen
        con.command('system')
        con.wait('0A>', at_cursor=True)
        print('PASS MBASIC80 from B and return to MP/M')
        for line in ('b:mac80 demo', 'b:mac80 omit $sz'):
            con.command(line)
            screen = con.wait('0A>' + line, prompt=True)
            report = screen.split('0A>' + line)[-1]
            assert 'CP/M MACRO ASSEM 2.1' in report, screen
            assert 'END OF ASSEMBLY' in report and 'Bdos Err' not in report, screen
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

    def output(name):
        run('cpmcp', '-T', 'raw', '-f', 'cpm86-320', 'result.img', '0:' + name, name)
        return (folder / name).read_bytes().split(b'\x1a')[0]

    for stem in ('demo', 'omit'):
        assert output(stem + '.hex') == b':030100003E2AC9CB\r\n:0000000000\r\n'
        assert b'0100 3E2A      LABEL:' in output(stem + '.prn')
    assert output('demo.sym') == b'0100 LABEL\r\n'
    directory = (folder / 'result.img').read_bytes()[4096:6144]
    assert all(directory[i:i+12] != b'\0OMIT    SYM' for i in range(0, len(directory), 32))
    print('PASS MAC80 default and $SZ output verified after shutdown')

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
