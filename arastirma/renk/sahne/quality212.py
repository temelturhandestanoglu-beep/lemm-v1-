"""Compare a synthetic reversible pan, fog, particle and stationary HUD on the 2.1.11 and current WARP paths."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import warp

W, H, N = 256, 144, 19
TEMPORAL = 2


def pairs():
    y, x = np.indices((H, W))
    for i in range(N):
        # Pan right, reverse at frame 8, then stop at frame 16.
        u = x + 8 - abs(8-min(i, 16))
        frame = np.empty((H, W, 4), 'u1')
        frame[..., :3] = (44+(11*u+3*y) % 126)[..., None]
        frame[..., 3] = (x+3*i) % 256
        for cx in (23, 39, 55, 71):
            frame[20:27, cx-3:cx+4, :3] = 104  # flat centres surrounded by motion
        frame[:48, 96:160, :3] = 104            # distant, motionless control
        frame[56:96, 10:144, :3] = 104
        frame[56:96, 46, :3] = 206
        if i < 10:
            frame[56:96, 28, :3] = 206
        else:
            frame[56:96, 56:61, :3] = 106     # lower contrast, unchanged stroke
        if i < 17:
            frame[56:96, 106, :3] = 206
        frame[56:96, 58, :3] = 110
        if i % 2:
            frame[76, 78, :3] = 227            # intermittent particle on a fog bank
        nr = frame.copy()
        nr[104:, :, :3] += ((u[104:]+y[104:]) % 2 * 4)[..., None].astype('u1')
        # Send a large reset between reversals, so the measured history is known.
        for cx, prior, now in ((23, 108, 104), (39, [107, 103, 101], [103, 105, 105]),
                               (71, 111, 115)):
            value = prior if i in (0, 8) else (135 if i == 7 else now)
            nr[20:27, cx-3:cx+4, :3] = value
        nr[20:27, 52:59, :3] = 104+(i % 2)*2
        nr[:48, 96:160, :3] = 108 if i == 0 else 104
        nr[56:96, 10:144, :3] = 70
        nr[56:96, 46, :3] = 161
        yield frame, nr


def compare(run):
    # The scene-only changes must not affect legacy guards or the independent spatial pass.
    for mode, hud in [(TEMPORAL, 1), (warp.BOTH, 0)]:
        assert np.array_equal(run(0, mode, hud), run(1, mode, hud)), ('unselected path', mode)
    for mode in (warp.BLACK, warp.LIGHT, warp.BOTH):
        old, new = (run(which, mode | TEMPORAL, 0) for which in range(2))
        for cx, target in [(23, 104), (39, [103, 105, 105])]:
            def residual(out):
                return np.abs(out[[1, 9], 23, cx, :3]-target).max(axis=1)
            before, after = residual(old), residual(new)
            print('TURN212 mode', mode, 'x', cx, 'max residual', before, '->', after, flush=True)
            assert before.min() > 3 and after.max() < .1
        for cx in (55, 71, 120):
            assert np.array_equal(old[:, 23, cx], new[:, 23, cx]), ('jitter/aligned/distant', mode, cx)
        assert new[1, 23, 55, 0] < 105 and new[1, 23, 120, 0] > 107
        assert np.array_equal(old[:, 110:], new[:, 110:]), 'moving texture or stopped camera'

    for temporal in (0, TEMPORAL):
        old, new = (run(which, warp.BLACK | temporal, 1) for which in range(2))
        for i, x in ((10, 28), (17, 106)):
            # Inner edge and its one-pixel widening must both release on the very first frame.
            roi = np.s_[76, [x-2, x-1, x+1, x+2], 0]
            assert (abs(new[i-1][roi]-104) < .1).all(), 'persistent border'
            assert (abs(old[i][roi]-104) < .1).all()
            assert (abs(new[i][roi]-70) < .1).all()
        assert abs(old[16, 76, 77, 0]-104) < .1, 'expected accumulated particle history'
        assert (abs(new[:, 76, 77, 0]-70) < .1).all(), 'particle became HUD'
        assert (abs(new[9:, 76, 46, 0]-206) < .1).all(), 'stationary stroke'
        assert (abs(new[10:, 76, 58, 0]-110) < .1).all(), 'soft antialiased stroke'
        print('HUD212 temporal', temporal, 'fog next to particle', old[16, 76, 77, 0],
              '->', new[16, 76, 77, 0], flush=True)


def main(previous):
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        prior = warp.compile_test(tmp, False, previous).rename(tmp / 'v211.exe')
        current = warp.compile_test(tmp, False)
        for i, (frame, nr) in enumerate(pairs()):
            frame.tofile(tmp / f'giris-{i:03d}.rgba')
            nr.tofile(tmp / f'nr-{i:03d}.rgba')

        def run(which, mode, hud):
            subprocess.run([(prior, current)[which], tmp, str(W), str(H), str(N), '0', '0', str(hud),
                            '0', str(mode)], cwd=tmp, check=True, timeout=120, stdout=subprocess.DEVNULL)
            result = np.stack([np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(H, W, 4)
                               for i in range(N)]).astype('f')*255
            alpha = (np.arange(W) + 3*np.arange(N)[:, None, None]) % 256
            assert np.isfinite(result).all() and (np.rint(result[..., 3]) == alpha).all()
            return result

        compare(run)
        print('PASS TURN212 history/HUD/particle/colour/texture/alpha')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
