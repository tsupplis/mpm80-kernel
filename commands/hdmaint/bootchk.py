"""Validate boot images and remove only known absolute-segment declarations."""
from pathlib import Path
import sys


def normalize(source, destination):
    # ASM86 emits these declaration-only AUX records for symbolic JMPF targets.
    # No executable data is removed. Unexpected declarations fail the build.
    expected = {
        "mbr": [b":02000085006019", b":02000085000079"],
        "loader": [],
        "bootsect": [b":0200008507C0B2", b":02000085302029"],
    }[source.stem]
    lines = source.read_bytes().splitlines()
    declarations = [line for line in lines if len(line) >= 9 and line.startswith(b":")
                    and int(line[7:9], 16) >= 0x85]
    if declarations != expected:
        raise SystemExit(f"Unexpected absolute-segment records: {declarations!r}")
    destination.write_bytes(b"\r\n".join(line for line in lines
                                         if line not in expected) + b"\r\n")


def stages(files):
    images = [Path(name).read_bytes() for name in files]
    if list(map(len, images)) != [512, 512, 6144]:
        raise SystemExit("Incorrect MBR, partition boot or loader size")
    for image in images[:2]:
        if image[-2:] != bytes.fromhex("55 aa"):
            raise SystemExit("Missing boot signature")
    return b"".join(images)


if __name__ == "__main__":
    action, target, *inputs = sys.argv[1:]
    if action == "normalize":
        normalize(Path(target), Path(inputs[0]))
    elif action == "pack":
        image = stages(inputs)
        with Path(target).open("w", newline="\r\n") as out:
            print(" name hdboot\n public stages\n cseg\nstages:", file=out)
            for i in range(0, len(image), 6):
                print(" db " + ",".join(f"0{b:02x}h" for b in image[i:i+6]), file=out)
            print(" end", file=out)
    elif action == "check":
        if Path(target).read_bytes().count(stages(inputs)) != 1:
            raise SystemExit("Missing or duplicate HDMAINT boot payload")
    else:
        raise SystemExit("Unknown action")
