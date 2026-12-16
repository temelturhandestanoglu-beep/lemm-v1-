"""D3D12 WARP comparison with 2.1.12. Local motion, still HUD edges and a moving particle."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import warp

W, H, N, TEMPORAL = 256, 144, 26, 2


def pairs():
    y, x = np.indices((H, W))
    for i in range(N):
        # Only 12 of 144 blocks are moving at first. The 5x5 core of each patch stays still.
        frame = np.full((H, W, 4), 104, 'u1')
        frame[..., 3] = (x+11*i) % 256
        pan = (60+(11*(x+i)+3*y) % 82)[..., None]
        frame[16:48, 16:112, :3] = pan[16:48, 16:112]
        for cx in (23, 39, 55, 71, 87, 103):
            radius = 3 if cx == 87 else 2
            frame[23-radius:24+radius, cx-radius:cx+radius+1, :3] = 104
        frame[23, [100, 106], :3] = 104  # two-sided motion
        if i >= 9:
            # A full pan allows the HUD mask to build. One bright particle circles a still
            # fog pixel while real stationary one-pixel subtitle strokes stay visible.
            frame[48:, :, :3] = pan[48:]
            frame[64:112, 16:144, :3] = 104
            frame[72:104, 40, :3] = 206
            frame[72:104, 68, :3] = 110
            if i >= 21:
                frame[72:104, [67, 69], :3] = 106
            dx, dy = ((1, 0), (0, 1), (-1, 0), (0, -1))[i % 4]
            frame[87+dy, 100+dx, :3] = 227
        nr = frame.copy()
        for cx in (23, 87, 103, 135):
            nr[21:26, cx-2:cx+3, :3] = 104 if i else 108
        nr[21:26, 37:42, :3] = [103, 105, 105] if i else [107, 103, 101]
        nr[21:26, 53:58, :3] = 104 + (i % 2)*2
        nr[21:26, 69:74, :3] = 115 if i else 111
        if i >= 9:
            nr[64:112, 16:144, :3] = 70
        yield frame, nr


def compare(run):
    for mode, hud in ((TEMPORAL, 1), (warp.BOTH, 0)):
        assert np.array_equal(run(0, mode, hud), run(1, mode, hud)), 'unselected path'
    for mode in (warp.BLACK, warp.LIGHT, warp.BOTH):
        old, new = (run(v, mode | TEMPORAL, 0) for v in range(2))
        for cx, target in ((23, 104), (39, [103, 105, 105])):
            a, b = (np.max(np.abs(r[1, 23, cx, :3] - target)) for r in (old, new))
            print('LOCAL213', mode, cx, 'old error', a, 'new error', b, flush=True)
            assert a > 3 and b < .1
        # Small noise, aligned detail, empty/two-sided rings and distant static texture.
        for cx in (55, 71, 87, 103, 135):
            assert np.array_equal(old[:9, 23, cx], new[:9, 23, cx]), ('control', mode, cx)
        assert new[1, 23, 55, 0] < 105
        assert np.all(new[1, 23, [87, 103, 135], 0] > 107)
        assert np.array_equal(old[:, 116:], new[:, 116:]), 'moving background'
    for temporal in (0, TEMPORAL):
        old, new = (run(v, warp.BLACK | temporal, 1) for v in (0, 1))
        a, b = (r[20, 87, 100, 0] for r in (old, new))
        print('MASK213', temporal, 'moving particle neighbour', a, '->', b, flush=True)
        assert abs(a - 104) < .1
        assert np.all(np.abs(new[9:, 87, 100, 0] - 70) < .1)
        assert np.all(np.abs(new[18:, 87, 40, 0] - 206) < .1), 'subtitle'
        assert np.all(np.abs(new[18:, 87, 68, 0] - 110) < .1), 'softened subtitle'


def main(previous):
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        old = warp.compile_test(tmp, False, previous).rename(tmp / 'v212.exe')
        current = warp.compile_test(tmp, False)
        for i, (source, nr) in enumerate(pairs()):
            source.tofile(tmp / f'giris-{i:03d}.rgba')
            nr.tofile(tmp / f'nr-{i:03d}.rgba')

        def run(which, mode, hud):
            subprocess.run([(old, current)[which], tmp, str(W), str(H), str(N), '0', '0',
                            str(hud), '0', str(mode)], check=True, timeout=120, cwd=tmp,
                           stdout=subprocess.DEVNULL)
            data = np.stack([np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(H, W, 4)
                             for i in range(N)]).astype('f')*255
            alpha = (np.arange(W) + 11*np.arange(N)[:, None, None]) % 256
            assert np.isfinite(data).all() and np.all(np.rint(data[..., 3]) == alpha)
            return data

        compare(run)
        print('PASS LOCAL213 motion/strokes/particle/alpha')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
