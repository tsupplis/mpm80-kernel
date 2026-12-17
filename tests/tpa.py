"""E200h placement study for the D200h kernel. Run after make.

The default report only reads the build. Guest tests apply the candidate
map to RAM in a disposable PCE guest at the loader handoff. Source ranges
are half open, in installed 8080 addresses. CSEG precedes DSEG.
"""
import argparse
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from struct import iter_unpack, pack, pack_into, unpack_from
import tempfile
import time

import banks
import clock
import dual
import slice
from banks import KERNEL, symbol
from mpm import guest

NATIVE_SHA = '05d2cfb14b4d3b273abcf8ffa97cb1c8f88174bf04d1fd02cb0bdcaef728e193'
OBJ = KERNEL / 'obj/mpm'
XDOS, OLD, NEW, BDOS, TOP = 0xc400, 0xd200, 0xe200, 0xe600, 0xf200

# Preserve the order of the XDOS instruction streams, apart from XDOSIF
# preceding CLBDOS so CLBDOS owns the last dispatch slots before RESBDOS.
# The RESBDOS object contributes to both segments in the same link.
CODE = [
    (0xc400, 0xd25c), (0xd2b0, 0xd3fa), (0xd40b, 0xd682),
    (0xd6a0, 0xd7cc), (0xd816, 0xda95), (0xdab3, 0xdbbd),
    (0xdcc9, 0xdd97),                           # XDOSIF procedures
    (0xdbbd, 0xdc23), (0xdc34, 0xdcc5),        # CLBDOS except ENDP and XBDOS
    (0xeae2, 0xeb18), (0xeb21, 0xec73),        # DMA, multi-record I/O and CHAIN
    (0xeca3, 0xf11b),                          # FUNC1 through LDACOLUMN
]
COMMON = [
    (0xde64, 0xe4c0, 'SYSDAT pointer, DATAPG, CLI through list state'),
    (0xd25c, 0xd2b0, 'INIT workspace and startup stacks'),
    (0xe4c0, 0xe5a3, 'Idle, queues and ATTACH'),
    (0xd3fa, 0xd40b, 'ATTACH error string'),
    (0xe5a3, 0xe5b9, 'XDOS workspace'),
    (0xd682, 0xd6a0, 'Abort table'),
    (0xe5b9, 0xe5bb, 'TPARAM'),
    (0xd7cc, 0xd816, 'XDOS function table'),
    (0xe5bb, 0xe5ea, 'Dispatcher state and stack'),
    (0xda95, 0xdab3, 'Process status table'),
    (0xdd97, 0xde64, 'MXProc, buffer, stack and saved state'),
    (0xdc23, 0xdc34, 'ENDP'),
    (0xdcc5, 0xdcc9, 'XBDOS'),
    (0xe5ea, 0xe600, 'XBDOS pointer, padding and dispatch vectors'),
    (0xe600, 0xeae2, 'RESBDOS vectors, stack, queues and disk handling'),
    (0xeb18, 0xeb21, 'Multi-record state'),
    (0xec73, 0xeca3, 'CLI name, CNSFUNC and FUNCTAB'),
    (0xf11b, 0xf200, 'Console strings, arrays and patch space'),
]


def relocations(name, base, size, installed):
    """Check that the relocation bits actually reproduce the installed module."""
    spr = (OBJ / (name + '.spr')).read_bytes()
    assert unpack_from('<H', spr, 1)[0] == size
    body = bytearray(spr[256:256+size])
    bits = spr[256+size:]
    for i in range(size):
        if bits[i // 8] & (0x80 >> (i % 8)):
            body[i] = (body[i] + (base >> 8)) & 255
            yield base+i-1, unpack_from('<H', body, i-1)[0]
    if name == 'xdos':
        # GENSYS supplies REMFL, SYSDAT and the banked procedure table.
        body[9:54] = installed[base+9:base+54]
    assert body == installed[base:base+size], name


def project():
    kernel = (KERNEL / 'mpm.sys').read_bytes()
    image = bytes(0x8400) + (OBJ / 'system.bin').read_bytes()
    assert kernel.endswith(image[0x8400:]) and symbol('FASTCOPY') == 1
    # Refuse to apply this study's source boundaries to a different layout.
    digest = sha256(image[XDOS:] + (KERNEL / 'v20bios.com').read_bytes()).hexdigest()
    assert digest == 'bb4b609b473a3ed7978c117f28e8d16f5b2680bd9c06cb68717efad930bcfcb1'
    print('Source CPM.SYS', sha256(kernel).hexdigest())
    order = [p for a, b in CODE for p in range(a, b)]
    first_data = XDOS + len(order)
    assert first_data >= NEW
    for a, b, label in COMMON:
        pos = XDOS + len(order)
        print(f'{pos:04X}-{pos+b-a-1:04X} {b-a:4}  {label}')
        order.extend(range(a, b))
    assert sorted(order) == list(range(XDOS, TOP)), 'gap or overlap'
    loc = {old: XDOS+i for i, old in enumerate(order)}
    assert loc[BDOS] == 0xec00 and loc[BDOS-6] == loc[BDOS]-6
    assert loc[0xe5f2] >> 8 == (loc[BDOS]-6) >> 8  # SYINIT uses high(MPMTOP)
    assert loc[0xde68] + 150 == loc[0xdefe]         # DATAPG to MSEGTBL
    assert loc[0xde68] + 599 == loc[0xe0bf]         # DATAPG to LSTATT
    assert loc[0xe700] & 255 == 0                  # COM BIOS table

    # Count references spanning different moves. CLI uses STKTBL-4 and
    # STKTBL-2, so those operands must follow the symbol, not the preceding code.
    fixes = dict(relocations('xdos', XDOS, 0x21f3, image))
    fixes.update(relocations('resbdos', BDOS, 0xc00, image))
    fixups = {}
    for site, target in fixes.items():
        assert loc[site+1] == loc[site]+1, hex(site)
        if site in (0xc5f9, 0xc6c6):
            assert target in (0xd258, 0xd25a)
            dest = loc[0xd25c] + target - 0xd25c
        elif site == 0xd970:
            # LXI SP,DSPSTK+24 ends just past the stack. Only in the
            # old link does this address coincide with XBDOSADR.
            assert image[site-1] == 0x31 and target == 0xe5ea
            dest = loc[target-1] + 1
        else:
            dest = loc[target]
        if dest != target:
            fixups[site] = dest
    print(f'{len(fixes)} relocation words, {len(fixups)} change target')

    table = 128 + symbol('RANGES')
    spans = iter_unpack('<HH', kernel[table:table+symbol('SPANLEN')])
    old = {p for start, words in spans for p in range(start, start+2*words)}
    assert len(old) == 4078 and min(old) >= OLD
    print(f'{sum(p < NEW for p in old)} refresh bytes below {NEW:04X}')
    # Two rounded endpoints are executable opcodes, RET before MXProc
    # and LDA after SHELLDMA. Reapply MOVSW alignment at the destinations.
    assert image[0xdd96] == 0xc9 and image[0xeb21] == 0x3a
    live = {loc.get(p, p) for p in old - {0xdd96, 0xeb21}}
    words = sorted({p & ~1 for p in live})
    assert words[0] >= NEW and 2*len(words) <= 4096
    runs = []
    for word in words:
        if not runs or runs[-1][1] != word:
            runs.append([word, word])
        runs[-1][1] += 2
    print(f'{NEW-0x103} TPA, {first_data-NEW} bytes before DSEG, '
          f'{len(words)*2} bytes in {len(runs)} runs, {65536-NEW} full copy', flush=True)
    return kernel[128:], image, loc, fixups, runs


def install(con, native, image, loc, fixups, runs):
    """Relocate the loaded image before its first instruction. No disk edits."""
    data = bytearray(image)
    for old, new in loc.items():
        data[new] = image[old]
    for site, dest in fixups.items():
        pack_into('<H', data, loc[site], dest)
    # GENSYS cross-module links outside the two SPR relocation bitmaps.
    for site in (0xc40a, 0xf54f, 0xf552, 0xf555, 0xf558):
        pack_into('<H', data, site, loc[unpack_from('<H', image, site)[0]])
    data[0xf708] = loc[BDOS] >> 8
    for i in (21, 25, 124):
        assert data[0xf700+i] == OLD >> 8
        data[0xf700+i] = NEW >> 8

    # The native immediate operands are specific to this build. Verify all
    # input bytes before relying on the offsets from PCBANK and PCCLOCK.
    assert sha256(native[0xe00:0x1230]).hexdigest() == NATIVE_SHA
    code = bytearray(native)
    table = symbol('RANGES')
    packed = b''.join(pack('<HH', a, (b-a)//2) for a, b in runs)
    end = table + len(packed)
    assert end < symbol('CLKORG') and not any(code[table+symbol('SPANLEN'):end])
    assert runs[-1] == [symbol('DSKSTART'), 0xfb80]
    code[table:end] = packed
    code[0xe93] = len(packed)
    for site, value in ((0xe65, NEW), (0xe78, (65536-NEW)//2), (0xeae, end-2),
                        (0xeed, NEW-128), (0x10e0, NEW), (0x11fb, loc[0xde68])):
        pack_into('<H', code, site, value)

    con.send('bs 51:2500 1 1\ngb')
    limit = time.monotonic() + 8
    for start, block in ((0xe00, code[0xe00:0x1230]), (0x7b00, data[XDOS:])):
        addr = f'51:{start:x}'
        assert con.read(addr, len(block), limit) == native[start:start+len(block)]
        (con.folder / 'layout.bin').write_bytes(block)
        con.send(f'load "layout.bin" bin {addr}')
        assert con.read(addr, len(block), limit) == block
    con.send('bc')
    print('DIAGNOSTIC E200h map loaded into PCE RAM', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--probe', action='store_true', help='test high COM, switching and preemption')
    mode.add_argument('--dual', action='store_true', help='test both sign-ons, VER80 and concurrent editing')
    mode.add_argument('--clock', action='store_true', help='test clock and scheduler with and without RTC')
    mode.add_argument('--bench', action='store_true', help='time VER80, PIP and SUBMIT')
    mode.add_argument('--trace', action='store_true', help='audit common memory at each bank change')
    mode.add_argument('--fixed', action='store_true', help='check both fixed-disk allocation vectors')
    options = parser.parse_args()
    layout = project()
    if not any(vars(options).values()):
        return

    @contextmanager
    def start(folder):
        with guest(folder) as con:
            install(con, *layout)
            yield con

    expected = banks.Layout(NEW, 20 * 4, 4090, '56.2K')
    if options.clock:
        for rtc in (True, False):
            with tempfile.TemporaryDirectory() as work:
                clock.check(Path(work), rtc, start, expected.tpa, NEW-3)
        return
    with tempfile.TemporaryDirectory() as work:
        if options.probe:
            slice.check(Path(work), NEW, start)
        elif options.dual:
            dual.check(Path(work), start, expected.tpa, NEW-3)
        else:
            banks.check(Path(work), options.trace, options.fixed, start, expected)


if __name__ == '__main__':
    main()
