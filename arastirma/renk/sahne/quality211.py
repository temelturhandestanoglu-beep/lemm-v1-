"""Exercise 2.1.10 and current SDR history, HUD border, and RGB8 hue recovery on D3D12 WARP."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import warp
from sdr210 import PATCHES, hue, Y

W, H = 256, 144


def pairs():
    for index in range(12):
        # A moving background, with two HUD strokes and three still source patches.
        frame = np.full((H, W, 4), 205 if index % 2 else 38, 'u1')
        frame[..., 3] = np.arange(W)
        frame[:, 6:66, :3] = 104
        frame[:, 68:84, :3] = 5
        frame[:, 115:146, :3] = 104
        frame[:, 137, :3] = 206
        if index < 10:
            frame[:, 127, :3] = 220
        else:
            frame[:, 126, :3] = 112
        nr = frame.copy()
        nr[:, 12:32, :3] = (121, 86, 104)[min(index, 2)]
        nr[:, 48:63, :3] = 104 + (index % 2)*2
        nr[:, 68:84, :3] = 5 if index else 14
        nr[:, 115:146, :3] = 70
        nr[:, 137, :3] = 161
        yield frame, nr
    # Only the final (no dither, no temporal) RGB8 quantizer is measured here.
    game = np.zeros((H, W, 4), 'u1')
    game[..., 3] = np.arange(W)
    nr = game.copy()
    for i, (a, b) in enumerate(PATCHES):
        game[:, i*32:(i+1)*32, :3] = a
        nr[:, i*32:(i+1)*32, :3] = b
    yield game, nr


def compare(run):
    old, new = (run(i, warp.BOTH | 2, 0) for i in range(2))
    # At each reversal on a locally constant source the old filter adds up to 3.4 stale levels.
    def error(out):
        return np.abs(out[1:3, 64, 22, 0] - [86, 104])
    assert error(old).min() > 3 and error(new).max() < .1, (error(old), error(new))
    assert old[1, 64, 76, 0] > 8 and abs(new[1, 64, 76, 0]-5) < .1
    assert np.array_equal(old[:12, :, 56], new[:12, :, 56])   # no weaker noise filtering
    assert new[1, 64, 56, 0] < 105
    print('SDR211 reversal residual', error(old), '->', error(new),
          'dark recovery', old[1, 64, 76, 0], '->', new[1, 64, 76, 0], flush=True)

    old, new = (run(i, warp.BLACK, 1) for i in range(2))
    assert abs(old[10, 64, 125, 0]-104) < .1  # obsolete widened mask
    assert abs(new[10, 64, 125, 0]-70) < .1
    for out in (old, new):
        assert abs(out[9, 64, 125, 0]-104) < .1
        assert (abs(out[9:12, :, 137, 0]-206) < .1).all(), 'persistent stroke'
    print('SDR211 released HUD border', old[10, 64, 125, 0], '->', new[10, 64, 125, 0], flush=True)

    src, nr = np.array(PATCHES, float).transpose(1, 0, 2)
    def patch_error(which):
        frame = run(which, warp.LIGHT, 0)[-1]
        out = np.rint(frame[64, 16::32, :3])
        diff = hue(out) - hue(src)
        return np.abs(np.degrees(np.arctan2(np.sin(diff), np.cos(diff)))).mean(), abs((out-nr) @ Y).max()
    err, drift = patch_error(0)
    final, drift2 = patch_error(1)
    print('SDR211 RGB8 mean hue error', err, '->', final, 'max Y shift', drift, '->', drift2, flush=True)
    assert final < .8*err and drift2 <= .51


def main(previous):
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        old = warp.compile_test(tmp, False, previous).rename(tmp / 'old.exe')
        current = warp.compile_test(tmp, False)
        images = list(pairs())
        for i, (frame, nr) in enumerate(images):
            frame.tofile(tmp / f'giris-{i:03d}.rgba')
            nr.tofile(tmp / f'nr-{i:03d}.rgba')

        def run(which, mode, hud):
            subprocess.run([(old, current)[which], tmp, str(W), str(H), str(len(images)), '0', '0',
                            str(hud), '0', str(mode)], check=True, timeout=120, cwd=tmp,
                           stdout=subprocess.DEVNULL)
            out = np.stack([np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(H, W, 4)
                            for i in range(len(images))]).astype(float)*255
            assert np.isfinite(out).all() and (np.rint(out[..., 3]) == np.arange(W)).all()
            return out

        compare(run)
        print('PASS SDR211 history/near-black/HUD/RGB8 hue/alpha')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
