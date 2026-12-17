"""Verify MP/M file commands against disposable directories and actual file bytes."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from mpm import KERNEL, ROOT, attach_roms, guest


def command(con, line, expected='', answer=None):
    con.command(line)
    marker = '0A>' + line
    if answer:
        con.wait('replace (Y/N)?', at_cursor=True)
        con.send('key ' + answer)
    screen = con.wait(marker, prompt=True, timeout=50)
    result = '\n'.join(screen.splitlines()[:24]).rsplit(marker, 1)[1]
    assert expected in result and result.rstrip().endswith('0A>'), screen


def directory(path):
    # Raw 320K directory. Include malformed names and ignore attribute bits.
    data = path.read_bytes()[4096:6144]
    return {bytes(b & 127 for b in data[i+1:i+12]) for i in range(0, len(data), 32)
            if data[i] == 0}


def check(folder):
    def run(*args):
        subprocess.run(args, cwd=folder, check=True, timeout=15)

    def fetch(disk, name):
        run(*copy, disk, '0:' + name, 'extract')
        return (folder / 'extract').read_bytes()

    def seed(disk, files):
        for name, data in files.items():
            (folder / 'seed').write_bytes(data)
            run(*copy, disk, 'seed', '0:' + name)

    media = ROOT / 'media'
    attach_roms(folder)
    shutil.copyfile(media / 'diskdefs', folder / 'diskdefs')
    twist = (sys.executable, ROOT / 'tools/pack_floppy_order.py')
    copy = ('cpmcp', '-T', 'raw', '-f', 'cpm86-320')
    run(*twist, 'untwist', media / 'mpm80-320.img', 'a.raw')
    assert fetch('a.raw', 'mpm.sys') == (KERNEL / 'mpm.sys').read_bytes()
    for tool in ('pip', 'ren', 'prlcom', 'cls'):
        assert fetch('a.raw', tool + '.prl') == (ROOT / 'commands' / tool / (tool + '.prl')).read_bytes()

    cls = fetch('a.raw', 'cls.prl')
    pip = fetch('a.raw', 'pip.prl')
    old = bytes(range(210))
    files = {'test.txt': bytes(range(128)), 'demo.prl': cls, 'bad.prl': bytes(128),
             'cut.prl': pip[:11*128], 'bad.com': old, 'cut.com': old, 'good.com': old,
             'keep.com': old, 'keep.$bk': old, 'busy.$cm': old, 'no.com': old,
             'ro.com': old, 'block.foo': b'B'*128, 'free.foo': b'F'*128}
    seed('a.raw', files)
    before = directory(folder / 'a.raw')
    # Retain the 320K geometry marker in the reserved track.
    track = (folder / 'a.raw').read_bytes()[:4096]
    (folder / 'b.raw').write_bytes(track + b'\xe5' * (316 * 1024))
    large = b''.join(i.to_bytes(4, 'little') + bytes([i % 255])*124 for i in range(960))
    other = {'d.$$$': large, 'e.$$$': b'E'*128, 'f.$$$': b'F'*128,
             'block.$$$': b'B'*128, 'z.$p$': b'Z'*128, 'start.bin': b'S'*128}
    seed('b.raw', other)
    # Reproduce an old blank-name entry without letting REN create one.
    raw = bytearray((folder / 'b.raw').read_bytes())
    pos = next(i for i in range(4096, 6144, 32) if raw[i:i+12] == b'\0START   BIN')
    raw[pos+1:pos+12] = b' ' * 11
    (folder / 'b.raw').write_bytes(raw)
    cfg = (media / 'mpm80.cfg').read_text()
    for i, drive in enumerate('ab'):
        run(*twist, 'twist', drive + '.raw', drive + '.img')
        cfg += f'\ndisk {{ drive={i} type="auto" file="{drive}.img" }}\n'
    (folder / 'test.cfg').write_text(cfg)
    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        command(con, 'ren =test.txt', 'Invalid File')
        command(con, 'ren a:test.txt=test.txt', 'Same file')
        command(con, 'ren test.*=test.*', 'Same file')
        command(con, 'ren new.txt=test.txt extra', 'Invalid File')
        command(con, 'ren none.txt=', 'Invalid File')
        command(con, 'ren start.bin=b:')
        command(con, 'ren b:end.bin=b:start.bin')
        command(con, 'pip b:d.txt=b:d.$$$', 'SOURCE IS WORK FILE')
        command(con, 'pip b:d.txt=test.txt,b:d.$$$', 'SOURCE IS WORK FILE')
        command(con, 'pip b:e.txt=test.txt')
        command(con, 'pip b:f.txt=absent.txt', 'FILE NOT FOUND')
        command(con, 'pip b:miss.txt=absent.txt', 'FILE NOT FOUND')
        command(con, 'pip b:join.txt=block.foo,free.foo')
        command(con, 'pip b:z.$$$=b:z.$p$', 'SOURCE IS WORK FILE')
        command(con, 'pip b:z.$$$=test.txt')
        command(con, 'pip b:x.$$$=test.txt[v]')
        command(con, 'pip b:=a:*.foo')
        command(con, 'pip b:out.txt=b:d.$$$')
        command(con, 'prlcom demo')
        command(con, 'prlcom demo demo.prl', 'Same file')
        command(con, 'prlcom bad bad.com', 'Unable to read header', 'y')
        command(con, 'prlcom cut cut.com', 'Bad data record', 'y')
        command(con, 'prlcom demo busy.com', 'Temporary file name in use')
        command(con, 'prlcom demo keep.com', 'Temporary file name in use')
        command(con, 'prlcom demo no.com', answer='n')
        command(con, 'set ro.com[ro]', 'read only')
        command(con, 'prlcom demo ro.com', 'Unable to save previous output', 'y')
        command(con, 'prlcom demo good.com', answer='y')

    for drive in 'ab':
        run(*twist, 'untwist', drive + '.img', drive + '.raw')
    other['end.bin'] = other.pop('start.bin')
    assert fetch('a.raw', 'test.txt') == files['test.txt']
    assert fetch('b.raw', 'end.bin') == other['end.bin']
    print('PASS REN missing target, same file, wildcard, trailing argument and blank-name recovery')
    for work in ('e.$$$', 'f.$$$', 'block.$$$', 'z.$p$'):
        del other[work]
    other.update({'e.txt': files['test.txt'], 'block.foo': files['block.foo'],
                  'z.$$$': files['test.txt'], 'x.$$$': files['test.txt'], 'free.foo': files['free.foo'], 'out.txt': large,
                  'join.txt': files['block.foo'] + files['free.foo']})
    expected = {a.upper().ljust(8).encode() + b.upper().encode() for a, b in
                (n.split('.') for n in other)}
    assert directory(folder / 'b.raw') == expected, directory(folder / 'b.raw') ^ expected
    for name, data in other.items():
        assert fetch('b.raw', name) == data, name
    print('PASS PIP work file reuse, protected inputs, verified $$$ output, concatenation, wildcard and 120 KiB copy')
    files['demo.com'] = files['good.com'] = cls[256:]
    assert directory(folder / 'a.raw') == before | {b'DEMO    COM'}
    for name, data in files.items():
        assert fetch('a.raw', name) == data, name
    print('PASS PRLCOM default name, replacement, cancellation and same-file refusal')
    print('PASS PRLCOM preserved files on short header, truncated data, work conflict and read-only target')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as work:
        check(Path(work))
