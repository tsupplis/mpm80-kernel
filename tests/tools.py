"""Check CLS, MORE, HEXCOM and ASM80 on a disposable disk."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from mpm import ROOT, attach_roms, guest


def check(folder):
    def run(*args):
        subprocess.run(args, cwd=folder, timeout=15, check=True)

    attach_roms(folder)
    shutil.copyfile(ROOT / 'media/diskdefs', folder / 'diskdefs')
    twist = ROOT / 'tools/pack_floppy_order.py'
    run(sys.executable, twist, 'untwist', ROOT / 'media/mpm80-320.img', 'raw.img')
    copy = ['cpmcp', '-T', 'raw', '-f', 'cpm86-320', 'raw.img']
    (folder / 'demo.txt').write_bytes(b''.join(f'line {i:02}\r\n'.encode() for i in range(1, 31)) + b'\x1a')
    (folder / 'demo.hex').write_bytes(b':03010000C3000039\r\n:00000001FF\r\n\x1a')
    (folder / 'phase.asm').write_bytes(b'\tORG\t100H\r\nX\tSET\t1\r\nY\tEQU\tX\r\n\tDB\tY\r\n\tEND\r\n\x1a')
    (folder / 'bad.asm').write_bytes(b'\tMVI\tA,UNDEF\r\n\tEND\r\n\x1a')
    run(*copy, 'demo.txt', 'demo.hex', 'phase.asm', 'bad.asm', '0:')
    run(*copy, 'phase.asm', '0:busy.asm')
    run(*copy, 'phase.asm', '0:locked.asm')
    run(*copy, 'demo.hex', '0:busy.$hx')
    for name in ('phase', 'absent', 'bad', 'busy', 'locked'):
        run(*copy, 'demo.hex', '0:' + name + '.hex')
    # Set the read-only attribute on the first extension byte.
    raw = folder / 'raw.img'
    image = bytearray(raw.read_bytes())
    entry = image.index(b'LOCKED  HEX', 4096, 6144)
    image[entry + 8] |= 0x80
    raw.write_bytes(image)
    run(sys.executable, twist, 'twist', 'raw.img', 'boot.img')
    (folder / 'test.cfg').write_text((ROOT / 'media/mpm80.cfg').read_text() +
                                     '\ndisk { drive=0 type="auto" file="boot.img" }\n')
    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        con.command('more demo.txt')
        screen = con.wait('[more]', timeout=10)
        assert 'line 23' in screen and 'line 24' not in screen, screen
        con.send('key Space')
        con.wait('line 30', prompt=True)
        print('PASS MORE pauses and resumes', flush=True)
        for key in 'cls':
            con.send(f'key {key}\nc 30000')
        con.wait('0A>cls', at_cursor=True)
        con.send('key Return')
        screen = con.wait('0A>', at_cursor=True)
        assert 'line 30' not in screen and 'Console 0' in screen, screen
        print('PASS CLS preserves the status row', flush=True)
        con.command('hexcom demo')
        screen = con.wait('HEXCOM', prompt=True, timeout=10)
        assert 'RECORDS WRITTEN 01' in screen, screen
        for line, marker in [('asm80', 'SOURCE FILE NAME ERROR'),
                             ('asm80 phase', 'END OF ASSEMBLY'),
                             ('asm80 absent', 'NO SOURCE FILE PRESENT'),
                             ('asm80 bad', 'UNDEF'),
                             ('asm80 locked', 'HEX FILE READ ONLY'),
                             ('asm80 busy', 'TEMP FILE EXISTS')]:
            con.command(line)
            screen = con.wait('0A>' + line, prompt=True)
            assert marker in screen.split('0A>' + line)[-1], screen

    run(sys.executable, twist, 'untwist', 'boot.img', 'raw.img')

    def read(name):
        run(*copy, '0:' + name, 'out.bin')
        return (folder / 'out.bin').read_bytes()

    assert read('demo.com') == b'\xc3\0\0'.ljust(128, b'\0')
    print('PASS HEXCOM produced the expected COM file')
    assert read('phase.hex').split(b'\x1a')[0] == b':0101000001FD\r\n:0000000000\r\n'
    print('PASS ASM80 SET followed by EQU emits 01')
    for name in ('absent.hex', 'bad.hex', 'locked.hex', 'busy.hex', 'busy.$hx'):
        assert read(name) == (folder / 'demo.hex').read_bytes(), name
    directory = raw.read_bytes()[4096:6144]
    scratch = [directory[i+1:i+9] for i in range(0, len(directory), 32)
               if directory[i] == 0 and directory[i+9:i+12] == b'$HX']
    assert scratch == [b'BUSY    '], scratch
    print('PASS ASM80 rejects missing names and preserves HEX and scratch files on errors')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp))
