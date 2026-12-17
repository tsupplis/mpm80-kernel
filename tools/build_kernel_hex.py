"""Combine ASM86 absolute code modules in the loader's 80 KiB memory layout."""
import sys
from pathlib import Path

# CS=0051h. The lowest possible guest bank starts at physical address 4000h.
LIMIT = 0x4000 - 0x510


def join(modules):
    spans = []
    output = []
    for name in modules:
        start, end = LIMIT, 0
        for line in Path(name).read_bytes().splitlines():
            record = bytes.fromhex(line[1:].decode('ascii'))
            if len(record) != record[0] + 5 or sum(record) % 256:
                raise ValueError(f'{name}: invalid H86 record')
            kind = record[3]
            if kind == 1:
                break
            if kind == 0x81:
                address = int.from_bytes(record[1:3], 'big')
                start = min(start, address)
                end = max(end, address + record[0])
            elif kind != 3:
                raise ValueError(f'{name}: unexpected record type {kind:02X}')
            output.append(line)
        else:
            raise ValueError(f'{name}: missing end record')
        if not 0 <= start < end <= LIMIT:
            raise ValueError(f'{name}: invalid native range {start:04X}..{end:04X}')
        for lo, hi, other in spans:
            if start < hi and lo < end:
                raise ValueError(f'{name} overlaps {other} at {max(lo, start):04X}h')
        spans.append((start, end, name))
    return b'\n'.join([*output, b':00000001FF', b''])


if __name__ == '__main__':
    sys.stdout.buffer.write(join(sys.argv[1:]))
