"""The motion frame generation reads in a game without motion vectors, before and after the repair (GuideRepair.h).

Two measures: the distance to the true motion, and what a wrong vector shows - the difference between the ground here and
the ground the vector points to in the frame before, in 8-bit steps. The repair asks the picture, so on a plain wall it
leaves a wrong vector that nobody can see; the limits are on what is seen, and the distance must not grow. Under a muzzle
flash the frame before is darker everywhere: there the distance alone counts.

Drawn scenes with known true motion (old_scenes217.py), the product's F5 engine and the product's repair on the D3D12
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
import old_scenes217 as s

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
    # scene: the ground around what -> the largest share of the guide's visible error that may be left. Where nothing
    # stands still on the screen, or everything changes at once, the repair only must not make anything worse. None: no
    # limit on what is seen (a flash).
    limits = {'play': {s.WEAPON: .33, s.CROSS: .33, s.TEXT: .28}, 'swap': {s.WEAPON: .45, s.CROSS: .4},
              'wall': {None: 1.02}, 'slow': {s.WALKER: 1.02, None: 1.02}, 'menu': {None: 1.02},
              'walk': {s.WEAPON: .8, None: 1.02}, 'flash': {None: None}}
    grid = np.meshgrid(np.arange(W, dtype='f4'), np.arange(H, dtype='f4'))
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
        luma = [f[0].astype('f4') @ np.array([.2126, .7152, .0722], 'f4') for f in frames]
        shown = lambda t, m: np.abs(luma[t]-cv2.remap(luma[t-1], grid[0]+m[..., 0], grid[1]+m[..., 1], cv2.INTER_LINEAR,
                                                      borderMode=cv2.BORDER_REPLICATE))
        # Only ground the frame before shows: what was behind the weapon then has no right vector.
        seen = {t: shown(t, frames[t][1]) < (4 if name != 'flash' else 256) for t in range(FIRST, LAST)}
        for what, limit in wanted.items():
            total, visible = np.zeros(2), np.zeros(2)
            for t in range(FIRST, LAST):
                kind = frames[t][2]
                if what is None:
                    where = np.ones((H, W), bool)
                else:
                    it = kind == what
                    where = grow(it, 18) & ~it & ((kind == s.WORLD) | (kind == s.NEAR))
                where &= seen[t]
                total += [e[t][where].mean() for e in far]
                visible += [shown(t, m[t])[where].mean() for m in (guide, read)]
            (before, after), (was, now) = total/(LAST-FIRST), visible/(LAST-FIRST)
            ok = (limit is None or now <= limit*was) and after <= 1.02*before
            print(f"{'PASS' if ok else 'FAIL'} {name:5s} {'all of it' if what is None else 'ground around the '+s.NAMES[what]:28s}"
                  f" visible error {was:.3f} -> {now:.3f} (x {now/was:.2f}, at most {limit or np.inf:.2f});"
                  f" vectors {before:.3f} -> {after:.3f} px",
                  flush=True)
            bad += [] if ok else [(name, what)]
    assert not bad, bad
    print('PASS the repair: weapon, crosshair, subtitle, plain wall, slow figure, weapon change, menu, walking, muzzle flash; NR reads the same bytes')


if __name__ == '__main__':
    main()
