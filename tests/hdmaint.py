"""Exercise HDMAINT.PRL, both consoles and a real hard disk boot in PCE."""
from pathlib import Path
import shutil
import struct
import tempfile

from mpm import ROOT, attach_roms, guest


CYL = 4 * 17 * 512
DRIVE = 'Hard disk drive (letter, Enter exits):'
MENU = 'Enter Exit:'
CONFIRM = 'type YES to write:'
STAGES = ROOT / 'commands/hdmaint'


def select(con, drive='c:', command='hdmaint'):
    con.command(command)
    con.wait(DRIVE, at_cursor=True)
    con.command(drive)


def option(con, answer, prompt):
    con.command(answer)
    return con.wait(prompt, at_cursor=True)


def finish(con, answer, marker, timeout=30):
    con.command(answer)
    screen = con.wait('0A>', at_cursor=True, timeout=timeout)
    assert marker in screen, screen


def switch(con, n):
    con.send(f'key +Ctrl +Alt {n+1} -Alt -Ctrl')
    con.wait(f'Console {n}')


def check_volume(image, slot, start, count):
    pos = 446 + slot * 16
    assert image[510:512] == b'\x55\xaa' and image[pos+4] == 0xdb
    assert struct.unpack_from('<II', image, pos+8) == (start*68, count*68)
    assert image[pos+1:pos+4] == bytes([0, 1, start])
    first = start * CYL
    assert image[first:first+1024] == (STAGES / 'bootsect.bin').read_bytes() * 2
    assert image[first+2048:first+8192] == (STAGES / 'loader.bin').read_bytes()
    label = image[first+1536:first+2048]
    assert sum(struct.unpack('<256H', label)) % 65536 == 0
    assert struct.unpack_from('<HHBB', label, 33) == (start, count, 4, 17)
    assert struct.unpack_from('<H', label, 54)[0] == (start+1)*4
    entries = struct.unpack_from('<H', label, 48)[0] + 1
    assert 0 < entries <= 1024
    directory = first + CYL
    assert image[directory:directory+entries*32] == b'\xe5' * (entries*32)


def check(folder):
    attach_roms(folder)
    floppy = folder / 'boot.img'
    source = ROOT / 'media/mpm80-320.img'
    shutil.copyfile(source, floppy)
    primary = folder / 'primary.img'
    second = folder / 'second.img'
    primary.write_bytes(bytes(80*CYL))
    # Keep an active foreign partition and nonzero data on the second disk.
    foreign = bytearray(20*CYL)
    foreign[440:444] = b'TEST'
    struct.pack_into('<8BII', foreign, 446, 128, 0, 1, 1, 6, 3, 17, 2, 68, 136)
    foreign[510:512] = b'\x55\xaa'
    foreign[CYL:3*CYL] = b'\x96' * (2*CYL)
    second.write_bytes(foreign)
    config = (ROOT / 'media/mpm80.cfg').read_text() + (
        '\ndisk { drive=128 type="image" file="primary.img" c=80 h=4 s=17 }\n'
        'disk { drive=129 type="image" file="second.img" c=20 h=4 s=17 }\n')
    cfg = folder / 'test.cfg'
    floppy_config = config + 'disk { drive=0 type="auto" file="boot.img" }\n'
    cfg.write_text(floppy_config.replace('file="primary.img"', 'file="primary.img" readonly=1'))
    protected = bytearray(foreign)
    protected[450] = 0xee
    second.write_bytes(protected)
    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        select(con, 'd')
        con.wait('Invalid or unsupported disk layout. No changes.', prompt=True)
        select(con)
        con.wait(MENU, at_cursor=True)
        option(con, '1', 'Enter for maximum):')
        option(con, '', CONFIRM)
        finish(con, 'yes', 'Disk or verification error at cylinder 1, sector offset 0.')
    assert primary.read_bytes() == bytes(80*CYL)
    assert second.read_bytes() == protected
    print('PASS HDMAINT rejected a protective MBR and left a failed installation unpublished', flush=True)

    second.write_bytes(foreign)
    cfg.write_text(floppy_config)

    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        select(con)
        assert 'Blank sector zero' in con.wait(MENU, at_cursor=True)
        switch(con, 1)
        con.wait('0A>', at_cursor=True)
        select(con, 'c')
        con.wait('Drive busy. No changes made.', prompt=True)
        switch(con, 0)
        con.wait(MENU, at_cursor=True)
        option(con, '9', DRIVE)
        # Disk C must already be free while console 0 holds disk D.
        option(con, 'd:', MENU)
        switch(con, 1)
        con.wait('0A>', at_cursor=True)
        select(con)
        con.wait(MENU, at_cursor=True)
        option(con, '1', 'Enter for maximum):')
        option(con, '', CONFIRM)
        finish(con, 'y', 'Cancelled. No changes.')
        switch(con, 0)
        con.wait(MENU, at_cursor=True)
        option(con, '', '0A>')
    assert primary.read_bytes() == bytes(80*CYL)
    assert second.read_bytes() == foreign
    print('PASS HDMAINT contention, drive change and cancellation preserved both disks', flush=True)

    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        select(con)
        con.wait(MENU, at_cursor=True)
        option(con, '1', 'Enter for maximum):')
        screen = option(con, '', CONFIRM)
        assert 'Initialize cylinders 1-79' in screen and 'Drive C:' in screen
        finish(con, 'yes', 'created and metadata verified.')
    image = primary.read_bytes()
    check_volume(image, 0, 1, 79)
    assert image[446] == 128 and image[:440] == (STAGES / 'mbr.bin').read_bytes()[:440]
    assert second.read_bytes() == foreign
    print('PASS HDMAINT created C: with active DBh entry, boot copies, loader, label and directory', flush=True)

    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        select(con, 'd')
        assert 'Free from cylinder 3' in con.wait(MENU, at_cursor=True)
        option(con, '3', 'Enter for suggested):')
        option(con, '4', MENU)
        option(con, '2', 'Enter for maximum):')
        assert 'Write-test all data zones' in option(con, '10', CONFIRM)
        finish(con, 'yes', 'created and metadata verified.', 120)
    mixed = second.read_bytes()
    check_volume(mixed, 1, 4, 10)
    assert mixed[:462] == foreign[:462] and mixed[462] == 0
    assert mixed[478:4*CYL] == foreign[478:4*CYL] and mixed[14*CYL:] == foreign[14*CYL:]
    assert primary.read_bytes() == image
    print('PASS HDMAINT surface test and custom start on D: preserved the active foreign partition and C:', flush=True)

    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        select(con, 'd')
        con.wait(MENU, at_cursor=True)
        finish(con, '1', 'Label and sector reads verified.', 60)
        select(con, 'd')
        con.wait(MENU, at_cursor=True)
        option(con, '6', 'Enter cancels):')
        option(con, '0', CONFIRM)
        finish(con, 'yes', 'Zone copied and replacement map verified.')
        select(con, 'd')
        con.wait(MENU, at_cursor=True)
        screen = option(con, '7', 'Enter returns to menu:')
        assert 'Spare zones consumed: 1' in screen, screen
        assert 'Data zone       Spare zone' in screen, screen
        assert [row.split() for row in screen.splitlines() if '->' in row] == [['0', '->', '152']]
        option(con, '', MENU)
        option(con, '', '0A>')
    mapped = second.read_bytes()
    label = mapped[4*CYL+1536:4*CYL+2048]
    assert sum(struct.unpack('<256H', label)) % 65536 == 0
    assert struct.unpack_from('<HHH', label, 68) == (1, 152, 0)
    assert mapped[14*CYL-2048:14*CYL] == mixed[5*CYL:5*CYL+2048]
    print('PASS HDMAINT verified D: and remapped the first directory zone to a spare', flush=True)

    # Damage just the boot copies and loader. Refresh must restore both.
    with second.open('r+b') as out:
        out.seek(4*CYL)
        out.write(b'\x96' * 1024)
        out.seek(4*CYL+2048)
        out.write(b'\x96' * 6144)
    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        for key, message in [('4', 'Partition boot and loader verified.'),
                             ('5', 'MBR bootstrap replaced and verified.'),
                             ('2', 'Partition table updated and verified.'),
                             ('8', 'Partition table updated and verified.'),
                             ('3', 'Partition table updated and verified.')]:
            select(con, 'd')
            con.wait(MENU, at_cursor=True)
            if key == '8':
                option(con, key, 'Active primary slot (1-4):')
                key = '1'
            option(con, key, CONFIRM)
            finish(con, 'yes', message)
    updated = second.read_bytes()
    assert updated[:440] == (STAGES / 'mbr.bin').read_bytes()[:440]
    assert updated[440:512] == foreign[440:512] and updated[512:] == mapped[512:]
    assert primary.read_bytes() == image
    print('PASS HDMAINT boot refresh, MBR replacement, activation and deletion preserved unrelated data', flush=True)

    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        for name in ('mpm.sys', 'hdmaint.prl', 'ver80.prl'):
            line = f'pip c:{name}=a:{name}'
            if name == 'ver80.prl':
                line += '[r]'  # PIP preserves SYS. Check VER80 by running it after boot.
            con.command(line)
            screen = con.wait(line, prompt=True, timeout=35)
            assert 'ERROR' not in screen, screen
        con.command('dir c:')
        screen = con.wait('MPM      SYS', prompt=True)
        assert 'HDMAINT  PRL' in screen, screen
    installed = primary.read_bytes()
    assert floppy.read_bytes() == source.read_bytes()
    # No floppy and no register injection. Execute the complete hard-disk boot chain.
    cfg.write_text(config.replace('boot = 0', 'boot = 128'))
    with guest(folder) as con:
        screen = con.wait('0C>', at_cursor=True)
        assert 'Loading MPM.SYS' in screen and 'MP/M II V2.0' in screen
        switch(con, 1)
        con.wait('0C>', at_cursor=True)
        con.command('ver80')
        con.wait('TPA Size (56.2K)')
        con.wait('0C>', at_cursor=True)
        select(con)
        screen = con.wait(MENU, at_cursor=True)
        assert 'Read only.' in screen and 'Delete CP/M' not in screen, screen
        option(con, '3', '0C>')
    assert primary.read_bytes() == installed and second.read_bytes() == updated
    print('PASS PIP installation, floppy-free C: boot on both consoles and read-only HDMAINT', flush=True)

    cfg.write_text(floppy_config)
    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        con.command('ren c:cpm.sys=c:mpm.sys')
        con.wait('0A>ren c:cpm.sys=c:mpm.sys', prompt=True)
        con.command('dir c:')
        con.wait('CPM      SYS', prompt=True)
    cfg.write_text(config.replace('boot = 0', 'boot = 128'))
    with guest(folder) as con:
        screen = con.wait('0C>', at_cursor=True)
        assert 'Loading CPM.SYS' in screen and 'MP/M II V2.0' in screen, screen
    print('PASS cold boot from CPM.SYS on the hard disk without a floppy', flush=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as work:
        check(Path(work))
