"""Exercise MP/M list ownership and COM1 on disposable PCE media."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tty

from mpm import KERNEL, ROOT, attach_roms, guest

TEXT = b'Tab\tAB\r\nEnd\r\n'
LONG = b'abcdefghij\r\n' * 400
# Distinguish NUL and FFh from the empty and error results of BDOS 52.
RX = b'\x00\xff\xfe\x80\x7f\nABC' + bytes(range(32, 127)) + b'\r\n'


def command(con, line, expected=''):
    con.command(line)
    marker = '0A>' + line
    screen = con.wait(marker, prompt=True)
    result = screen.rsplit(marker, 1)[1]
    assert expected in result and '\n'.join(screen.splitlines()[:24]).rstrip().endswith('0A>'), screen
    return result


def printing(con, paper):
    def printed(size):
        limit = time.monotonic() + 20
        while paper.stat().st_size < size:
            con.frame(limit)

    command(con, 'printer 0', 'List Number = 0')
    result = command(con, 'printer 7', 'Invalid list number, ignored')
    assert 'List Number = 0' in result, result
    command(con, 'pip lst:=one.txt')
    assert paper.read_bytes() == b'previous\r\n' + TEXT
    print('PASS printer selection and exact LST output appended to LPT1', flush=True)

    command(con, 'spool one.txt', 'Spooler detaching')
    prefix = b'previous\r\n' + TEXT + TEXT.expandtabs(8)
    printed(len(prefix))
    command(con, 'stopsplr', 'Spooler not running')
    assert paper.read_bytes() == prefix
    print('PASS detached SPOOL expanded tabs, stopped at Ctrl-Z and released LPT1', flush=True)

    command(con, 'spool *.txt[d]', 'Illegal File Name')
    command(con, 'spool drop.txt[d] missing.txt', "Can't Open File")
    assert paper.read_bytes() == prefix
    command(con, 'spool drop.txt[d] one.txt', 'Spooler detaching')
    prefix += b'drop\r\n' + TEXT.expandtabs(8)
    printed(len(prefix))
    command(con, 'stopsplr', 'Spooler not running')
    assert paper.read_bytes() == prefix
    command(con, 'dir drop.txt', 'File not found')
    print('PASS SPOOL [D] deleted only the named file after printing', flush=True)

    command(con, 'spool long.txt[d]', 'Spooler detaching')
    printed(len(prefix) + 32)
    con.send('key +Ctrl +Alt 2 -Alt -Ctrl')
    con.wait('Console 1')
    con.wait('0A>', at_cursor=True)
    command(con, 'ver80', 'TPA Size (56.2K)')
    command(con, 'pip lst:=one.txt', 'PRINTER BUSY')
    command(con, 'stopsplr 01', 'Invalid console number')
    command(con, 'stopsplr 0 extra', 'Invalid console number')
    command(con, 'stopsplr 0', 'Spooler aborted')
    command(con, 'stopsplr 0', 'Spooler not running')
    stopped = paper.read_bytes()
    assert len(prefix) < len(stopped) < len(prefix) + len(LONG)
    assert (prefix + LONG).startswith(stopped)
    command(con, 'pip lst:=one.txt')
    assert paper.read_bytes() == stopped + TEXT
    con.send('key +Ctrl +Alt 1 -Alt -Ctrl')
    con.wait('Console 0')
    con.wait('0A>', at_cursor=True)
    command(con, 'ver80', 'TPA Size (56.2K)')
    print('PASS list exclusion, cross-console cancellation and reuse of both banks and LPT1', flush=True)


def serial(con):
    log = (con.folder / 'pce.log').read_text(errors='replace')
    path = re.search(r'char-pty: (\S+)', log)
    assert path, 'No PCE COM1 pseudo-terminal'
    fd = os.open(path[1], os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        tty.setraw(fd)
        # MP/M may leave the work file on abort. Retry RX immediately
        # and read back ONE before reusing its work name.
        for target in ('one.txt', 'rx.txt'):
            con.command('pip ' + target + '=rdr:')
            con.wait('Reading RDR: until Ctrl-Z', at_cursor=True)
            con.send('key +Ctrl c -Ctrl')
            con.wait('(Y/N) ?', at_cursor=True)
            con.send('key y')
            con.wait('0A>', at_cursor=True)
        con.command('pip rx.txt=rdr:')
        con.wait('Reading RDR: until Ctrl-Z', at_cursor=True)
        con.send('key +Ctrl c -Ctrl')
        con.wait('(Y/N) ?', at_cursor=True)
        con.send('key n')
        con.wait('(Y/N) ?n', at_cursor=True)
        con.send('key +Ctrl +Alt 2 -Alt -Ctrl')
        con.wait('Console 1')
        con.wait('0A>', at_cursor=True)
        command(con, 'ver80', 'TPA Size (56.2K)')
        con.send('key +Ctrl +Alt 1 -Alt -Ctrl')
        con.wait('(Y/N) ?n', at_cursor=True)
        sent = os.write(fd, RX + b'\x1a')
        assert sent == len(RX) + 1
        con.wait('0A>', at_cursor=True)
        command(con, 'pip pun:=one.txt')
        expected = bytes(40) + TEXT + b'\x1a' + bytes(40)
        actual = bytearray()
        limit = time.monotonic() + 10
        while len(actual) < len(expected):
            con.frame(limit)
            try:
                actual.extend(os.read(fd, 512))
            except BlockingIOError:
                continue
        assert actual == expected, actual
        command(con, 'pip one.cpy=one.txt')
        print('PASS PUN transmitted the complete file with punch leader, EOF and trailer', flush=True)
    finally:
        os.close(fd)


def check(folder):
    def run(*args):
        subprocess.run(args, cwd=folder, check=True, timeout=15)

    media = ROOT / 'media'
    attach_roms(folder)
    shutil.copyfile(media / 'diskdefs', folder / 'diskdefs')
    twist = (sys.executable, ROOT / 'tools/pack_floppy_order.py')
    copy = ('cpmcp', '-T', 'raw', '-f', 'cpm86-320')
    run(*twist, 'untwist', media / 'mpm80-320.img', 'raw.img')
    run(*copy, 'raw.img', '0:MPM.SYS', 'boot.sys')
    assert (folder / 'boot.sys').read_bytes() == (KERNEL / 'mpm.sys').read_bytes()
    run(*copy, 'raw.img', '0:PIP.PRL', 'pip.prl')
    assert (folder / 'pip.prl').read_bytes() == (ROOT / 'commands/pip/pip.prl').read_bytes()
    (folder / 'one.txt').write_bytes(TEXT + b'\x1aignored')
    (folder / 'long.txt').write_bytes(LONG + b'\x1a')
    (folder / 'drop.txt').write_bytes(b'drop\r\n\x1a')
    run(*copy, 'raw.img', 'one.txt', 'long.txt', 'drop.txt', '0:')
    run(*twist, 'twist', 'raw.img', 'boot.img')
    cfg = (media / 'mpm80.cfg').read_text() + '\ndisk { drive=0 type="auto" file="boot.img" }\n'
    paper = folder / 'printer.txt'
    paper.write_bytes(b'previous\r\n')
    (folder / 'test.cfg').write_text(cfg)
    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        printing(con, paper)
        serial(con)
    run(*twist, 'untwist', 'boot.img', 'received.img')
    run(*copy, 'received.img', '0:long.txt', 'savedlong.txt')
    assert (folder / 'savedlong.txt').read_bytes().startswith(LONG + b'\x1a')
    print('PASS STOPSPLR rejected malformed numbers and cancellation preserved the file')
    directory = (folder / 'received.img').read_bytes()[4096:6144]
    for i in range(0, len(directory), 32):
        if directory[i] == 0:
            assert directory[i+1:i+12] not in (b'ONE     $$$', b'RX      $$$')
    run(*copy, 'received.img', '0:one.cpy', 'one.cpy')
    assert (folder / 'one.cpy').read_bytes().startswith(TEXT + b'\x1aignored')
    run(*copy, 'received.img', '0:rx.txt', 'rx.txt')
    data = (folder / 'rx.txt').read_bytes()
    assert data == RX.ljust(128, b'\x1a'), data
    print('PASS RDR system abort, work file reuse and N to resume', flush=True)
    print('PASS RDR yielded to console 1 and preserved NUL, FFh and CP/M text padding', flush=True)

    # Reuse the disk with no ports. A failed transfer must preserve RX.TXT.
    (folder / 'test.cfg').write_text(re.sub(r'^(parport|serial) .*$', '', cfg, flags=re.M))
    with guest(folder) as con:
        con.wait('0A>', at_cursor=True)
        command(con, 'pip lst:=one.txt', 'PRINTER NOT READY')
        command(con, 'spool one.txt', 'Printer not ready')
        command(con, 'spool one.txt[d]', 'Printer not ready')
        command(con, 'pip pun:=one.txt', 'SERIAL I/O')
        command(con, 'pip rx.txt=rdr:', 'SERIAL I/O')
        command(con, 'ver80', 'TPA Size (56.2K)')
    run(*twist, 'untwist', 'boot.img', 'offline.img')
    run(*copy, 'offline.img', '0:one.txt', 'savedone.txt')
    assert (folder / 'savedone.txt').read_bytes().startswith(TEXT + b'\x1aignored')
    run(*copy, 'offline.img', '0:rx.txt', 'saved.txt')
    assert (folder / 'saved.txt').read_bytes() == data
    print('PASS absent LPT1 and COM1 reported errors and preserved the existing file', flush=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as work:
        check(Path(work))
