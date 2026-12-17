"""Check the two TMP command lines using actual PC keys."""
from pathlib import Path
import shutil
import tempfile

from mpm import ROOT, attach_roms, guest


def check(folder):
    attach_roms(folder)
    shutil.copyfile(ROOT / 'media/mpm80-320.img', folder / 'boot.img')
    (folder / 'test.cfg').write_text((ROOT / 'media/mpm80.cfg').read_text() +
                                  '\ndisk { drive=0 type="auto" file="boot.img" }\n')
    with guest(folder) as con:
        def typekeys(*parts):
            for part in parts:
                for key in ([part[1:]] if part.startswith('@') else part):
                    con.send(f'key {key}\nc 30000')

        def line(text):
            return con.wait(text, at_cursor=True, timeout=10)

        line('0A>')
        con.command('ver80')
        con.wait('TPA Size (56.2K)',prompt=True)
        typekeys('@Up')
        line('0A>ver80')
        typekeys('@Home','x','@Home','@Delete','@End','@Left','@Backspace','8','@Right')
        line('0A>ver80')
        typekeys('@Return')
        assert line('0A>').count('TPA Size (56.2K)')==2
        print('PASS recall and editing with PC navigation keys', flush=True)
        typekeys('@+Ctrl w -Ctrl','@+Ctrl b -Ctrl','@+Ctrl k -Ctrl','console')
        line('0A>console')
        typekeys('@+Ctrl +Alt 2 -Alt -Ctrl')
        con.wait('Console 1')
        line('0A>')
        con.command('user 1')
        line('1A>')
        con.command('user')
        assert 'User Number = 1' in con.wait('1A>user', prompt=True).split('1A>user')[-1]
        typekeys('@Up')
        line('1A>user')
        typekeys('@+Ctrl +Alt 1 -Alt -Ctrl')
        line('0A>console')
        typekeys('@Return')
        con.wait('Console = 0',prompt=True)
        typekeys('@Return','@Up')
        line('0A>console')
        typekeys('@+Ctrl +Alt 2 -Alt -Ctrl')
        line('1A>user')
        print('PASS independent recall and unfinished lines on both consoles', flush=True)

        typekeys('@+Ctrl x -Ctrl', 'a' * 126, 'b')
        line('a' * 49)
        typekeys('@Home', '@+Ctrl k -Ctrl', 'cnsole', '@Home', '@Right', 'o', '@End')
        line('1A>console')
        typekeys('@Return')
        con.wait('Console = 1', prompt=True)
        print('PASS editing at the CLI limit and across an 80-column wrap', flush=True)
        typekeys('bad', '@+Ctrl u -Ctrl', 'us', '@+Ctrl e -Ctrl', 'er', '@+Ctrl r -Ctrl')
        line('user')
        typekeys('@Return')
        con.wait('User Number = 1', prompt=True)
        typekeys('@+Ctrl w -Ctrl')
        line('1A>user')
        print('PASS continuation, retype and Ctrl-W recall', flush=True)


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp))
