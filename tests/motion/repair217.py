"""The motion frame generation reads in a game without motion vectors, before and after the repair (GuideRepair.h).

Drawn scenes with known true motion (stay_scenes.py), the product's F5 engine and the product's repair on the D3D12
software device. No game picture, no physical GPU, no frame generation: what XeFG makes of the difference was measured
on branch work/lemmylevni-2.1.17-sabit-maske (arastirma/akis).
  python repair217.py REPAIR217_EXE"""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stay_scenes as s

W, H, LAST, FIRST = 1920, 1080, 12, 4


def grow(mask, r):
    return cv2.dilate(mask.astype('u1'), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*r+1, 2*r+1))) > 0


def run(exe, tmp, mode):
    done = subprocess.run([exe, tmp, str(W), str(H), str(LAST), mode], text=True, capture_output=True, timeout=1500)
    assert done.returncode == 0, done.stderr[-2000:]
    return [np.fromfile(tmp/f, '<f2').reshape(LAST, H, W, 2).astype('f4') for f in ('guide.bin', 'read.bin')]


def main():
    exe, bad = Path(sys.argv[1]).resolve(), []
    subprocess.run([exe, 'resize'], check=True, timeout=600)
    # scene: (what, where) -> largest share of the guide's error that may be left. Where nothing stands still on the
    # screen, or everything changes at once, the repair only must not make the motion worse.
    limits = {'play': {s.WEAPON: .8, s.CROSS: .8, s.TEXT: .8}, 'swap': {s.WEAPON: .9, s.CROSS: .9},
              'wall': {None: 1.02}, 'slow': {s.WALKER: 1.02, None: 1.02}, 'menu': {None: 1.02}}
    for name, wanted in limits.items():
        scene = s.scene(name, W, H)
        frames = [scene.picture(t) for t in range(LAST)]
        with TemporaryDirectory() as root:
            tmp = Path(root)
            with (tmp/'input.bin').open('wb') as f:
                for p, _, _ in frames:
                    np.dstack([p, np.full((H, W), 255, 'u1')]).tofile(f)
            guide, same = run(exe, tmp, 'off')
            assert np.array_equal(guide, same), 'off: frame generation reads another motion'
            nr, read = run(exe, tmp, 'on')
        assert np.array_equal(guide, nr), 'the repair changed what NR reads'
        # Distance to the true motion, at most 16 px a pixel: how far a lost vector points does not matter.
        far = [np.minimum(np.linalg.norm(m-np.array([f[1] for f in frames]), axis=-1), 16) for m in (guide, read)]
        for what, limit in wanted.items():
            total = np.zeros(2)
            for t in range(FIRST, LAST):
                kind = frames[t][2]
                if what is None:
                    where = np.ones((H, W), bool)
                else:
                    it = kind == what
                    where = grow(it, 18) & ~it & ((kind == s.WORLD) | (kind == s.NEAR))
                total += [e[t][where].sum()/max(1, where.sum()) for e in far]
            before, after = total/(LAST-FIRST)
            ok = after <= limit*before
            print(f"{'PASS' if ok else 'FAIL'} {name:5s} {'all of it' if what is None else 'ground around the '+s.NAMES[what]:28s}"
                  f" guide {before:.3f} px -> frame generation reads {after:.3f} px (at most {limit:.2f} of it)", flush=True)
            bad += [] if ok else [(name, what)]
    assert not bad, bad
    print('PASS the repair: weapon, crosshair, subtitle, plain wall, slow figure, weapon change, menu; NR reads the same bytes')


if __name__ == '__main__':
    main()
