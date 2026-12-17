"""Build one OS or development floppy, using the CP/M-86 on-disk layout.

Inputs are passed explicitly by Make. The OS kernel is installed as CPM.SYS.
A development floppy has the same boot-track geometry marker for BIOS login.
Publish only after cpmtools has installed every file on the temporary image.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

from pack_floppy_order import convert
from pack_floppy_320 import create_image


def build(args):
    size = args.size
    fmt = f'cpm86-{size}'
    with tempfile.TemporaryDirectory(dir=args.output.parent) as temp:
        image = Path(temp) / 'floppy.img'
        if size == 320:
            create_image(image, args.boot, args.loader, fmt)
        else:
            image.write_bytes(bytes([0xe5]) * (size * 1024))
            subprocess.run(['mkfs.cpm', '-f', fmt, image], check=True)
            boot, loader = args.boot.read_bytes(), args.loader.read_bytes()
            if not (0 < len(boot) <= 510 and 0 < len(loader) <= 1792):
                raise ValueError('Boot stages exceed the reserved loader area')
            with image.open('r+b') as out:
                out.write(boot)
                out.seek(510)
                out.write(bytes((1, size // 10)))
                out.seek(0x900)
                out.write(loader)
        copy = ['cpmcp', '-T', 'raw', '-f', fmt, image]
        if args.system:
            subprocess.run([*copy, args.system, '0:CPM.SYS'], check=True)
        subprocess.run([*copy, *args.files, '0:'], check=True)
        if args.sys_attr:
            # MP/M searches user 0 for system commands after a USER change.
            subprocess.run(['cpmchattr', '-T', 'raw', '-f', fmt, image, 's',
                            *('0:' + name for name in args.sys_attr)], check=True)
        if size == 320:
            image.write_bytes(convert(image.read_bytes(), to_logical=False))
        image.replace(args.output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--size', type=int, choices=(320, 720, 1440), required=True)
    parser.add_argument('--boot', type=Path, required=True)
    parser.add_argument('--loader', type=Path, required=True)
    parser.add_argument('--system', type=Path)
    parser.add_argument('--sys-attr', nargs='+', help='user 0 files to mark as system files')
    parser.add_argument('output', type=Path)
    parser.add_argument('files', nargs='+', type=Path)
    build(parser.parse_args())
