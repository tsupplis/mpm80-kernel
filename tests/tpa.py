"""Qualify the linked nucleus and the last private 128-byte DMA record in PCE."""
from hashlib import sha256
from pathlib import Path
import re
import shutil
from struct import pack, unpack_from
import subprocess
import sys
import tempfile
import time

from banks import symbol
from mpm import KERNEL, ROOT, attach_roms, guest


def check_link():
    """Relocate the SPR independently and verify the GENSYS vector transfers."""
    kernel = (KERNEL / 'mpm.sys').read_bytes()
    print(f'CPM.SYS {sha256(kernel).hexdigest()} fastcopy={symbol("FASTCOPY")}', flush=True)
    obj = KERNEL / 'obj/mpm'
    image = bytes(0x8400) + (obj / 'system.bin').read_bytes()
    assert kernel.endswith(image[0x8400:]) and len(kernel) == 44928
    spr = (obj / 'xdos.spr').read_bytes()
    size = unpack_from('<H', spr, 1)[0]
    assert size == 0x2e00
    body = bytearray(spr[256:256+size])
    bits = spr[256+size:]
    for i in range(size):
        if bits[i // 8] & (0x80 >> (i % 8)):
            body[i] = (body[i] + 0xc4) & 255
    assert body[9:12] == b'\xc3\x09\xec'  # linked JMP RESREM
    assert image[0xf708] == 0xec and image[0xf70b] == 0xc4
    assert image[0xf715] == image[0xf719] == image[0xf77c] == 0xe2
    assert image[0xf54e:0xf554] == body[0x280c:0x2812]  # bank selectors
    assert image[0xf554:0xf55a] == body[3:9]            # PDISP and XBDOS
    body[9:12] = body[0x2809:0x280c]  # REMFL
    body[12:14] = b'\x00\xf7'         # BOOTDAT
    body[14:54] = image[0x9f04:0x9f2c]  # BNKXDOS procedures
    assert body == image[0xc400:0xf200]
    print('PASS 46-page XDOS/RESBDOS link, GENSYS vectors and both E200h descriptors')
    return kernel, image


def writer():
    # Keep the stack away from the high buffer. Fill E180..E1FC with
    # 125..1, leaving the following three-byte CALL 5 jump untouched.
    code = bytearray.fromhex('31 00 10 21 80 e1 3e 7d 77 23 3d c2 08 01')

    def bdos(function, de=0x5c):
        # LXI D,argument / MVI C,function / CALL 5
        code.extend(pack('<BHBBBH', 0x11, de, 0x0e, function, 0xcd, 5))

    bdos(22)  # make the file named in the default FCB
    for start in (0xe180, 0xe181):
        bdos(26, start)
        bdos(21)
    bdos(16)
    code.extend(b'\xc3\0\0')  # warm boot
    return code


def transfers(con):
    # A declined transfer retries through the ordinary XIOS bank selectors.
    # DODISK is the point where both paths commit to one actual disk request.
    decline, disk, dma = (symbol(name, 'pcdisk') for name in ('DECLINE', 'DODISK', 'DMA'))
    output = symbol('VIDPUT')
    con.wait('0A>', at_cursor=True)
    con.command('dma edge.dat')
    for pc in (decline, disk, output):
        con.send(f'bs 51:{pc:x} 1 1')
    limit = time.monotonic() + 20
    requests = []
    retry = None
    with (con.folder / 'pce.log').open('rb') as log:
        log.seek(0, 2)
        while time.monotonic() < limit:
            con.send('gb\ns cpu')
            screen = con.frame(limit, clocks=0)
            status = log.read().split(b'-gb')[-1]
            regs = dict(re.findall(rb'\b([A-Z]{2})=([0-9A-F]{4})\b', status))
            pc = int(regs[b'IP'], 16)
            if pc == output:
                if int(regs[b'CX'], 16) & 255 == ord('>') and screen[:24*81].rstrip().endswith('0A'):
                    con.send('bc')
                    con.wait('0A>', at_cursor=True)
                    break
                continue
            start = int.from_bytes(con.read(f'51:{dma:x}', 2, limit), 'little')
            if pc == decline:
                retry = start
                continue
            assert pc == disk and retry in (None, start)
            if start in (0xe180, 0xe181):
                assert int(regs[b'DX'], 16) in (0x1000, 0x2000)
                requests.append((start, retry is None))
            retry = None
        else:
            raise AssertionError(f'No return to TMP after {requests}')
    assert requests == [(0xe180, bool(symbol('FASTCOPY'))), (0xe181, False)], requests
    print('PASS E180h followed the selected copy mode and E181h used the XIOS fallback')


def check(folder):
    kernel, image = check_link()

    def run(*args):
        subprocess.run(args, cwd=folder, check=True, timeout=15)

    media = ROOT / 'media'
    attach_roms(folder)
    shutil.copyfile(media / 'diskdefs', folder / 'diskdefs')
    twist = ROOT / 'tools/pack_floppy_order.py'
    copy = ['cpmcp', '-T', 'raw', '-f', 'cpm86-320']
    run(sys.executable, twist, 'untwist', media / 'mpm80-320.img', 'raw.img')
    run(*copy, 'raw.img', '0:CPM.SYS', 'boot.sys')
    assert (folder / 'boot.sys').read_bytes() == kernel
    (folder / 'dma.com').write_bytes(writer())
    run(*copy, 'raw.img', 'dma.com', '0:DMA.COM')
    run(sys.executable, twist, 'twist', 'raw.img', 'boot.img')
    (folder / 'test.cfg').write_text((media / 'mpm80.cfg').read_text() +
                                     '\ndisk { drive=0 type="auto" file="boot.img" }\n')
    with guest(folder) as con:
        transfers(con)
    run(sys.executable, twist, 'untwist', 'boot.img', 'result.img')
    run(*copy, 'result.img', '0:EDGE.DAT', 'edge.dat')
    record = bytes(range(125, 0, -1)) + image[0xc406:0xc409]
    assert (folder / 'edge.dat').read_bytes() == record + record[1:] + image[0xe200:0xe201]
    print('PASS both DMA records matched byte for byte after shutdown')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as work:
        check(Path(work))
