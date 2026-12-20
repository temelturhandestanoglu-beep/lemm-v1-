"""Lemmylevni 2.1.3: the product F5 engine on WARP (warp.cpp). A runtime smoke test of the motion engine, not a
quality measurement: it must start, stay valid on a moving texture, follow a known global shift and stay still on a
still picture. F5's sources are pinned separately (tests/lemmylevni2/fg-korunan.txt, smooth_lock.py)."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

H, W, FRAMES, SHIFT, BORDER = 216, 384, 14, 6, 24


def texture(seed):
    rng = np.random.default_rng(seed)
    a = rng.integers(0, 256, (H, W)).astype('f')
    # A little blur keeps the block match well posed without flattening the texture.
    return np.rint((a + np.roll(a, 1, 0) + np.roll(a, 1, 1) + np.roll(a, 1, (0, 1))) / 4).astype('u1')


def record(exe, folder, frames, prepared):
    h, w = frames[0].shape
    for i, luma in enumerate(frames):
        rgba = np.repeat(luma[:, :, None], 4, axis=2)
        rgba[:, :, 3] = 255
        rgba.tofile(folder / f'giris-{i:03}.rgba')
    cmd = [exe, str(folder), str(w), str(h), str(len(frames))]
    done = subprocess.run(cmd + (['--prepared'] if prepared else []), capture_output=True, text=True, timeout=300)
    print(done.stdout, end='')
    if done.returncode:
        print(f'::error::warp.cpp exit {done.returncode}: {done.stderr.strip()}')
        sys.exit(1)
    valid = [line.split('valid=')[1].startswith('1') for line in done.stdout.splitlines() if 'valid=' in line]
    assert len(valid) == len(frames), done.stdout
    flows = [np.fromfile(folder / f'f5-{i:03}.f16', '<f2').reshape(h, w, 2) for i in range(len(frames))]
    return valid, flows, done.stdout


def run(exe, folder, frames):
    # Compare direct init + zeroed guides against background init + NaN prefill, every pixel.
    valid, ref, flags = record(exe, folder, frames, False)
    for path in folder.glob('f5-*.f16'):
        path.unlink()
    prepared, got, other_flags = record(exe, folder, frames, True)
    assert flags == other_flags and valid == prepared, 'flow validity or scene-cut flags changed'
    for i, ok in enumerate(valid):
        if ok:
            assert np.isfinite(got[i]).all(), f'frame {i}: non-finite pixels after NaN prefill'
            assert ref[i].tobytes() == got[i].tobytes(), f'frame {i}: different FP16 motion'
        else:
            assert np.isnan(got[i]).all(), f'frame {i}: partial write to invalid motion'
    return valid, [f.astype('f') for f in got]


def interior(flow):
    return flow[BORDER:-BORDER, BORDER:-BORDER].reshape(-1, 2)


def main(exe):
    picture = texture(2113)
    with TemporaryDirectory() as path:
        folder = Path(path)
        # The picture moves SHIFT pixels to the left per frame: each pixel came from SHIFT pixels to its right.
        valid, flows = run(exe, folder, [np.roll(picture, -SHIFT * i, axis=1) for i in range(FRAMES)])
        moving = [i for i, ok in enumerate(valid) if ok]
        for i in moving:
            assert np.isfinite(flows[i]).all(), f'frame {i}: non-finite motion'
        med = [np.median(interior(flows[i]), axis=0) for i in moving]
        print('moving: valid frames', moving, 'median x', [round(float(m[0]), 3) for m in med],
              'median y', [round(float(m[1]), 3) for m in med])
        late = [m for i, m in zip(moving, med) if i >= FRAMES // 2]
        ok = len(moving) >= 3 and len(late) >= 2 and all(abs(abs(m[0]) - SHIFT) <= 1 and abs(m[1]) <= 1 for m in late)
        if not ok:
            print(f'::error::F5 on WARP: valid {moving}, late medians {[[round(float(v), 3) for v in m] for m in late]}')
            sys.exit(1)
        sign = 'previous minus current' if late[-1][0] > 0 else 'current minus previous'
        print(f'::notice::F5 on WARP follows a {SHIFT} px shift ({sign}); valid frames {len(moving)}/{FRAMES}')

        for f in folder.iterdir():
            f.unlink()
        valid, flows = run(exe, folder, [picture] * FRAMES)
        still = [i for i, ok in enumerate(valid) if ok]
        for i in still:
            assert np.isfinite(flows[i]).all(), f'still frame {i}: non-finite motion'
        # Frames F5 does not mark valid are not used as guides, so only the valid ones are held to the bound.
        worst = max((float(np.median(np.abs(interior(flows[i])))) for i in still), default=0.)
        if worst > .5:
            print(f'::error::F5 on WARP, still picture: valid {still}, median motion up to {worst:.3f} px')
            sys.exit(1)
        print(f'::notice::F5 on WARP, still picture: median motion up to {worst:.3f} px over {len(still)} valid frames')
        # Exercise both partially occupied thread-group edges.
        odd = np.pad(picture, ((0, 1), (0, 1)), mode='wrap')
        valid, _ = run(exe, folder, [np.roll(odd, -SHIFT * i, axis=1) for i in range(FRAMES)])
        assert any(valid), 'no valid odd-resolution frames'
        print(f'::notice::F5 on WARP: {odd.shape[1]}x{odd.shape[0]}, {sum(valid)} full FP16 writes identical')
    print('F5 WARP: PASS')


if __name__ == '__main__':
    main(sys.argv[1])
