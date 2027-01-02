"""Lemmylevni 2.1.14 (P0): the image guard of 2.1.13 against 2.1.14 on D3D12 WARP, every buffer, bit for bit.

2.1.14 replaces the Blocks pass with Changes when tone and colour are off (the same reduction and division of the
changed-pixel share, without the OKLab means nothing reads then), with Blocks standing in when Changes cannot be made.
tests/guard214_warp.cpp runs the guard of b78b5356 (2.1.13) and the current one in the same process on the same moving
frames (a panning scene with a still HUD, a flashing marker, still frames and cuts), with resets, invalidation, idle
frames, temporal toggles, a smaller active extent and the scene SDR options, and after every frame compares the output,
the HUD mask, the previous frame kept for the HUD, the temporal history, the changed share and the block means
(whole with tone/colour, their .w without) on their own. The tone/colour path runs too. On a frame that starts the
HUD history again 2.1.13 reads a previous frame that is not valid (unwritten on new textures); there 2.1.14's changed
share must be exactly 1 instead of equal to 2.1.13's, and a separate check fills the previous frame of both with two
contents before an invalidated frame: 2.1.13's share follows it, 2.1.14's does not, the images stay identical. Sizes: 323x193 and 643x367
(partial 16x16 blocks), 1920x1080, 2560x1440 and 3840x2160. The D3D12 debug layer validates every submission when it
is available (WARP214_AGILITY_DIR: a folder with D3D12Core.dll and d3d12SDKLayers.dll, placed beside the test).
WARP time is software time on the CPU, printed for the large sizes only; it is not a GPU measurement.
2.1.23 has another halo rule: 2.1.13 is read with that rule in the place of its own (halo_rule223.py), so the cases with the halo
option still compare everything else bit for bit.

  python tests/lemmylevni2/guard214.py [<2.1.13 GoruntuKoruma.h>]   (Windows, MSVC environment)
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from halo_rule223 import with_rule  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
AMD = ROOT / 'OptiScaler/dlssnr/amd'
BASE = 'b78b5356fda0624f7f3f0bdeec8029e1e37f2f0c'
BLACK, LIGHT, PRESENT = 512, 1024, 8192


def namespaced(text, ns):
    """The header in its own namespace with every member public, so both versions live in one test."""
    text = text.lstrip('\ufeff').replace('\r\n', '\n')
    assert text.count('#pragma once\n') == 1 and text.count('namespace AmdPreSr\n{\n') == 1
    assert text.count('class GoruntuKoruma\n{\n') == 1
    text = text.replace('#pragma once\n', '', 1)
    text = text.replace('namespace AmdPreSr\n{\n', f'namespace {ns}\n{{\nusing namespace ::AmdPreSr;\n', 1)
    text = text.replace('class GoruntuKoruma\n{\n', 'struct GoruntuKoruma\n{\n', 1)
    return text.replace('\n  private:\n', '\n  public:\n')


def case(tone, colour, hud, dither, mode):
    return f'{tone}/{colour}/{hud}/{dither}/{mode}'


# HUD or temporal history without tone and colour: the path 2.1.14 changed.
LIGHT_CASES = [case(0, 0, 1, 0, m) for m in (0, 2, 10, 16, 34, 2 | BLACK | LIGHT | 8, BLACK | LIGHT | PRESENT)]
LIGHT_CASES += [case(0, 0, .5, 1, m) for m in (0, 2, 40)]
LIGHT_CASES += [case(0, 0, 0, 0, m) for m in (2, 10, 34)]
# Tone/colour: Blocks in both.
FULL_CASES = [case(.35, .25, .4, 1, m) for m in (0, 2, 10)] + [case(1, 0, 0, 0, 0), case(0, 1, 1, 0, 2)]

SIZES = [
    # width, height, frames, cases
    (323, 193, 16, LIGHT_CASES + FULL_CASES),
    (643, 367, 12, LIGHT_CASES + FULL_CASES),
    (1920, 1080, 10, [case(0, 0, 1, 0, m) for m in (0, 2, 10, 34, 2 | BLACK | LIGHT | 8, BLACK | LIGHT | PRESENT)]
     + [case(0, 0, .5, 1, 40), case(0, 0, 0, 0, 2), case(.35, .25, .4, 1, 2), case(0, 1, 1, 0, 2)]),
    (2560, 1440, 8, [case(0, 0, 1, 0, m) for m in (0, 2, 34, 2 | BLACK | LIGHT | 8)]
     + [case(0, 0, 0, 0, 2), case(.35, .25, .4, 1, 2)]),
    (3840, 2160, 8, [case(0, 0, 1, 0, m) for m in (0, 2, 34)] + [case(0, 0, 0, 0, 10), case(.35, .25, .4, 1, 2)]),
]


def main():
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        if len(sys.argv) > 1:
            prior = Path(sys.argv[1]).read_text(encoding='utf-8-sig')
        else:
            prior = subprocess.check_output(['git', 'show', BASE + ':OptiScaler/dlssnr/amd/GoruntuKoruma.h'],
                                            cwd=ROOT).decode('utf-8-sig')
        current = (AMD / 'GoruntuKoruma.h').read_text(encoding='utf-8-sig')
        (tmp / 'guard_before.h').write_text(namespaced(with_rule(prior), 'Guard213'), encoding='utf-8')
        (tmp / 'guard_after.h').write_text(namespaced(current, 'Guard214'), encoding='utf-8')
        exe = tmp / 'guard214_warp.exe'
        subprocess.run(['cl', '/nologo', '/std:c++20', '/O2', '/EHsc', '/MT', '/utf-8', '/DNOMINMAX', '/I' + str(tmp),
                        '/I' + str(AMD), str(ROOT / 'tests/guard214_warp.cpp'), '/Fe:' + str(exe),
                        '/Fo:' + str(tmp) + os.sep], cwd=tmp, check=True, stdout=subprocess.DEVNULL)
        agility = os.environ.get('WARP214_AGILITY_DIR')
        if agility:
            shutil.copytree(agility, tmp / 'D3D12')
        frames = 0
        for w, h, n, cases in SIZES:
            args = [str(exe), str(w), str(h), str(n)] + (['--timing'] if w >= 1920 else []) + cases
            r = subprocess.run(args, cwd=tmp, capture_output=True, text=True, timeout=2400)
            sys.stdout.write(r.stdout)
            if r.returncode:
                sys.stdout.write(r.stderr)
                raise SystemExit(f'FAIL guard214 {w}x{h}: exit {r.returncode}')
            for line in r.stdout.splitlines():
                if line.startswith('TOTAL'):
                    frames += int(line.split(': ')[1].split(' frames')[0])
            sys.stdout.flush()
        print(f'PASS guard214: {frames} frames, 2.1.13 and 2.1.14 identical in output, HUD mask, previous frame, '
              f'temporal history, changed share and block means at 323x193, 643x367, 1920x1080, 2560x1440, 3840x2160')


if __name__ == '__main__':
    main()
