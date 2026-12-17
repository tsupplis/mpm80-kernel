"""Run DFORM against disposable floppies and boot one after installing MPM.SYS."""
from pathlib import Path
import shutil
import tempfile

from mpm import ROOT, attach_roms, guest


def check(folder):
    attach_roms(folder)
    media = ROOT / 'media'
    source = media / 'mpm80-320.img'
    boot = folder / 'boot.img'
    target = folder / 'target.img'
    shutil.copyfile(source, boot)
    cfg = (media / 'mpm80.cfg').read_text() + (
        '\ndisk { drive=0 type="auto" file="boot.img" }\n'
        'disk { drive=1 type="auto" file="target.img" readonly=%d }\n')
    config = folder / 'test.cfg'
    config.write_text(cfg % 0)

    def format_disk(line, prompt, answer, expected):
        con.command(line)
        con.wait(prompt + ' (Y/N)?', at_cursor=True, timeout=5)
        con.send('key ' + answer)
        screen = con.wait('0A>', at_cursor=True, timeout=90)
        result = screen.split('0A>' + line)[-1].split('0A>')[0]
        assert expected in result, screen

    erase = 'Erase 320K floppy B:'
    seed = b'\x96' * (320*1024)
    target.write_bytes(seed)
    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        for line in ('dform', 'dform c:', 'dform b: [320] [720]', 'dform b: [vq]', 'dform b: [q] junk'):
            con.command(line)
            screen = con.wait('0A>' + line, prompt=True, timeout=5)
            assert 'DFORM drive:' in screen.split('0A>' + line)[-1], screen
        format_disk('dform b:', erase, 'n', 'Cancelled.')
        format_disk('dform a:', 'Erase 320K floppy A:', 'y', 'Refused.')
    assert boot.read_bytes() == source.read_bytes()
    assert target.read_bytes() == seed
    print('PASS DFORM syntax, cancellation and boot refusal leave both disks unchanged', flush=True)

    config.write_text(cfg % 1)
    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        format_disk('dform b:', erase, 'y', 'Disk I/O failed.')
        format_disk('dform b: [q]', erase, 'y', 'Disk I/O failed.')
    assert target.read_bytes() == seed
    print('PASS DFORM releases a read-only target after failure', flush=True)

    config.write_text(cfg % 0)
    for size, options in ((320, ''), (720, ' [720] [v]'), (1440, ' [1440q]')):
        target.write_bytes(b'\x96' * (size*1024))
        with guest(folder) as con:
            con.wait('0A>', at_cursor=True)
            if size == 320:
                con.command('dform b: [320v]')
                con.wait(erase + ' (Y/N)?', at_cursor=True)
                con.send('key y')
                con.wait('Formatting...', at_cursor=True)
                con.send('key +Ctrl c -Ctrl')
                con.wait('Cancelled. Disk may be partially formatted.', prompt=True)
            status = 'Verification skipped.' if 'q' in options else 'Verified.'
            format_disk('dform b:' + options, f'Erase {size}K floppy B:', 'y',
                        'Format complete. ' + status)
        # Compare every byte, including the two boot stages and capacity marker.
        track = (media / f'mpm80-{size}.img').read_bytes()[:4096]
        assert target.read_bytes() == track + b'\xe5' * (size*1024-4096)
        assert boot.read_bytes() == source.read_bytes()
        print(f'PASS DFORM {size} KiB complete disk matches boot track and E5 fill', flush=True)

    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        con.command('pip b:mpm.sys=a:mpm.sys')
        con.wait('0A>pip b:mpm.sys=a:mpm.sys', prompt=True, timeout=30)
        con.command('dir b:')
        con.wait('MPM      SYS', prompt=True)
    shutil.copyfile(target, boot)
    with guest(folder) as con:
        screen = con.wait('0A>', at_cursor=True)
        assert 'Loading MPM.SYS' in screen and 'MP/M II V2.0' in screen, screen
    print('PASS copied MPM.SYS using PIP and booted the formatted disk as A:', flush=True)

    # Rename all extents using the running system, then cold boot the same disk.
    shutil.copyfile(source, boot)
    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        con.command('ren b:cpm.sys=b:mpm.sys')
        con.wait('0A>ren b:cpm.sys=b:mpm.sys', prompt=True)
        con.command('dir b:')
        con.wait('CPM      SYS', prompt=True)
    shutil.copyfile(target, boot)
    with guest(folder) as con:
        screen = con.wait('0A>', at_cursor=True)
        assert 'Loading CPM.SYS' in screen and 'MP/M II V2.0' in screen, screen
    print('PASS cold boot from CPM.SYS on the formatted floppy', flush=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as work:
        check(Path(work))
