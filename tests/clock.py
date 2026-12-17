"""Check the MP/M clock and scheduler against the guest's BIOS ticks."""
from datetime import datetime, timedelta
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from mpm import ROOT, KERNEL, attach_roms, guest


def prepare(folder, rtc=True):
    def run(*args):
        subprocess.run(args, cwd=folder, check=True, timeout=15)

    media = ROOT / 'media'
    attach_roms(folder)
    shutil.copyfile(media / 'diskdefs', folder / 'diskdefs')
    twist = ROOT / 'tools/pack_floppy_order.py'
    copy = ['cpmcp', '-T', 'raw', '-f', 'cpm86-320']
    run(sys.executable, twist, 'untwist', media / 'mpm80-320.img', 'raw.img')
    run(*copy, 'raw.img', '0:MPM.SYS', 'boot.sys')
    assert (folder / 'boot.sys').read_bytes() == (KERNEL / 'mpm.sys').read_bytes()
    run(*copy, 'raw.img', ROOT / 'tests/spin/delay.prl', '0:DELAY.PRL')
    if rtc:
        for name in ('aaaaaa', 'bbbbbb', 'cccccc', 'dddddd'):
            (folder / 'part.txt').write_bytes(name.upper().encode() + b'\r\n\x1a')
            run(*copy, 'raw.img', 'part.txt', '0:' + name + '.txt')
        # MP/M II stores creation and update timestamps in a label and
        # per-file XFCBs. Use existing directory space on the test copy.
        def stamp(year, month, day):
            count = (datetime(year, month, day) - datetime(1977, 12, 31)).days
            return count.to_bytes(2, 'little') + b'\x12\x34'

        image = bytearray((folder / 'raw.img').read_bytes())
        free = [i for i in range(4096, 6144, 32) if image[i] == 0xe5]
        for offset, kind, name, mode, created, updated in [
                (free[0], 0x20, b'Y2K     TST', 0x31, (1999, 12, 31), (2000, 2, 29)),
                (free[1], 0x10, b'DELAY   PRL', 0, (2026, 12, 17), (2079, 1, 2))]:
            entry = bytes([kind]) + name + bytes([mode]) + bytes(11)
            image[offset:offset+32] = entry + stamp(*created) + stamp(*updated)
        (folder / 'raw.img').write_bytes(image)
    run(sys.executable, twist, 'twist', 'raw.img', 'boot.img')
    config = (media / 'mpm80.cfg').read_text()
    assert 'rtc = 1' in config
    if not rtc:
        config = config.replace('rtc = 1', 'rtc = 0')
    (folder / 'test.cfg').write_text(config + '\ndisk { drive=0 type="auto" file="boot.img" }\n')


def check(folder, rtc):
    prepare(folder, rtc)
    before = datetime.now()
    with guest(folder) as con:
        def ticks(start=0):
            data = con.read('40:6c', 4, time.monotonic() + 3)
            return (int.from_bytes(data, 'little') - start) % 0x1800b0

        con.wait('0A>', at_cursor=True)
        con.command('tod')
        screen = con.wait('0A>tod', prompt=True)
        stamp = screen.split('0A>tod', 1)[1].splitlines()[1].strip()
        if rtc:
            # PCE takes local time at boot. TOD displays whole seconds.
            # Allow for rounding and the guest advancing before the first prompt.
            after = datetime.now()
            sample = before.replace(microsecond=0) - timedelta(seconds=1)
            while sample <= after + timedelta(seconds=2):
                weekday = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')[sample.weekday()]
                if stamp == f'{weekday} {sample:%m/%d/%y %H:%M:%S}':
                    break
                sample += timedelta(seconds=1)
            else:
                raise AssertionError((stamp, before, after))
            print(f'PASS boot time from PC RTC {stamp}', flush=True)
            today, tomorrow = 'Wed 02/28/24', 'Thu 02/29/24'
        else:
            assert stamp.startswith('Mon 09/14/81 00:00:'), stamp
            print('PASS no RTC preserved the MP/M initial date', flush=True)
            today, tomorrow = 'Thu 12/31/81', 'Fri 01/01/82'

        def rollover(today, tomorrow):
            con.command(f'tod {today[4:]} 23:59:56')
            con.wait('Strike key to set time')
            start = ticks()
            con.send('key Return')
            con.wait(f'{today} 23:59:56', prompt=True)
            schedule = f'sched {tomorrow[4:]} 00:00 ver80'
            con.command(schedule)
            screen = con.wait(schedule, prompt=True)
            assert 'TPA Size' not in screen, screen
            # The first second may be partial. Allow three to four seconds
            # plus up to eight BIOS ticks for launching and printing VER80.
            screen = con.wait('TPA Size (56.2K)')
            elapsed = ticks(start)
            assert 54 <= elapsed <= 81, (elapsed, screen)
            assert 'TPA Limit (0xE1FD)' in screen, screen
            con.command('tod')
            screen = con.wait(f'{tomorrow} 00:00:', prompt=True)
            assert screen.count('TPA Size') == 1, screen
            print(f'PASS {tomorrow} rollover and scheduled VER80 after {elapsed} BIOS ticks', flush=True)

        rollover(today, tomorrow)
        if not rtc:
            return

        # The old 45-byte cutoff silently omitted the last source.
        when = 'sched 02/29/24 00:00'
        con.command(when + 'xver80')
        con.wait('Missing command separator', prompt=True)
        con.command(when + ' ' + 'a' * 63)
        con.wait('Command exceeds 62 characters', prompt=True)
        con.command(when + ' pip con:=aaaaaa.txt,bbbbbb.txt,cccccc.txt,dddddd.txt')
        screen = con.wait('DDDDDD', prompt=True)
        lines = [row.strip() for row in screen.splitlines()]
        end = lines.index('DDDDDD') + 1
        assert lines[end-4:end] == ['AAAAAA', 'BBBBBB', 'CCCCCC', 'DDDDDD'], screen
        print('PASS SCHED kept all four PIP sources and rejected invalid commands', flush=True)

        con.command('show label:')
        screen = con.wait('Y2K     .TST', prompt=True)
        assert '12/31/99 12:34  02/29/00 12:34' in screen, screen
        print('PASS SHOW label creation in 1999 and update on leap day 2000', flush=True)
        con.command('sdir delay.prl')
        screen = con.wait('DELAY    PRL', prompt=True)
        assert '01/02/79 12:34  12/17/26 12:34' in screen, screen
        print('PASS SDIR file creation in 2026 and update in 2079', flush=True)

        # Continuous console writes leave few IRQs in user code.
        con.send('key +Ctrl +Alt 2 -Alt -Ctrl')
        con.wait('Console 1')
        con.wait('0A>', at_cursor=True)
        con.command('tod p')
        con.wait(f'{tomorrow} 00:00:')
        con.send('key +Ctrl +Alt 1 -Alt -Ctrl')
        con.wait('Console 0')
        con.command('delay')
        limit = time.monotonic() + 20
        bank = None
        while time.monotonic() < limit:
            screen = con.frame(limit)
            if bank is None:
                for seg in ('1000', '2000'):
                    if con.read(seg + ':80', 1, limit) == b'\x01':
                        bank = seg
                        start = ticks()
                        break
            elif con.read(bank + ':80', 1, limit) == b'\x02':
                break
        else:
            raise AssertionError(f'DELAY did not complete in bank {bank}\n{screen}')
        elapsed = ticks(start)
        # XDOS wakes after 36 + 1 logical ticks. Allow for sampling,
        # the 19th PC interrupt in some seconds and dispatch latency.
        assert 36 <= elapsed <= 40, elapsed
        con.wait('Delay complete', prompt=True)
        print(f'PASS XDOS delay under continuous output took {elapsed} BIOS ticks', flush=True)
        con.send('key +Ctrl +Alt 2 -Alt -Ctrl')
        con.wait('Console 1')
        con.send('key Space')
        con.wait('0A>', at_cursor=True)
        print('PASS continuous TOD display returned to the second prompt', flush=True)

        # Console 1 has no earlier VER80 output that could satisfy this wait.
        rollover('Fri 12/31/99', 'Sat 01/01/00')
        for short, expected in [('02/29/00', 'Tue'), ('01/02/78', 'Sun'),
                                ('01/02/79', 'Mon'), ('01/02/80', 'Wed')]:
            con.command(f'tod {short} 12:34:56')
            con.wait('Strike key to set time', at_cursor=True)
            con.send('key Return')
            con.wait(f'{expected} {short} 12:34:56', prompt=True)
        con.command('tod 02/29/01 12:34:56')
        con.wait('Illegal time/date specification', prompt=True)
        print('PASS TOD century cutoff and February 29 in 2000 versus 2001', flush=True)


if __name__ == '__main__':
    for rtc in (True, False):
        with tempfile.TemporaryDirectory() as work:
            check(Path(work), rtc)
