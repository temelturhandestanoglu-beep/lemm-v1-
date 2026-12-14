"""Exhaustive grey ramp and randomized colour patch comparisons on WARP, using the real CS 5.0 path."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import warp

Y = np.array([.2126, .7152, .0722])
BATCHES = 12
SIDE = 256
SIZE = 3*SIDE


def chroma(a):
    return a - (a @ Y)[..., None]


def pairs():
    # Every possible pair of 8-bit neutral input and neutral NR output.
    a = np.arange(SIDE, dtype=float)
    grey = np.broadcast_to(a[None, :, None], (SIDE, SIDE, 3))
    yield grey, grey.transpose(1, 0, 2)
    rng = np.random.default_rng(13462)
    for _ in range(BATCHES):
        src = rng.integers(0, 256, (SIDE, SIDE, 3)).astype('d')
        shape = (SIDE, SIDE, 1)
        answer = (src @ Y)[..., None] + chroma(src)*rng.uniform(.47, 1.31, shape)
        answer += rng.normal(0, 12, shape) + rng.normal(0, 1.7, src.shape)
        yield src, np.rint(answer).clip(0, 255)
    yield src, src


def write_pairs(tmp):
    for i, (src, answer) in enumerate(pairs()):
        for name, value in [('giris', src), ('nr', answer)]:
            rgba = np.full((SIZE, SIZE, 4), 255, 'u1')
            rgba[..., :3] = value.repeat(3, 0).repeat(3, 1)
            rgba.tofile(tmp / f'{name}-{i:03d}.rgba')


def measure(tmp, exe, label):
    subprocess.run([exe, tmp, str(SIZE), str(SIZE), str(BATCHES+2), '0', '0', '0', '0', str(warp.BOTH)],
                   check=True, timeout=300)
    bounds = regressions = worse_y = worse_chroma = samples = neutral = 0
    errors = np.zeros(4)
    for i, (src, answer) in enumerate(pairs()):
        # The centre pixel's 3x3 neighbourhood contains only its own test colour.
        f16 = np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(SIZE, SIZE, 4)
        assert np.isfinite(f16).all() and (f16[..., 3] == 1).all()
        out = np.rint(f16[1::3, 1::3, :3].astype('d')*255)
        bounds += ((out < 0) | (out > 255)).any(-1).sum()
        if not i:
            assert not np.ptp(out, axis=-1).any()
            assert (np.abs(out-src) <= np.abs(answer-src)).all()
            assert ((src-out)*(src-answer) >= 0).all()
            if label == 'current':
                # Coherent bright losses like the measured WaW bands, modelled as flat patches.
                restored = [int(out[nr, game, 0])-nr for game,nr in
                            ((224,165), (232,168), (240,180), (216,160))]
                print('HIGHLIGHT recovery in 8-bit levels', restored, flush=True)
                assert all(20 <= gain <= 26 for gain in restored)
                assert out[204,224,0] == 214  # Modest loss keeps the original 10-level cap.
                assert out[100,180,0] <= 110
                assert out[240,230,0] == 240  # Never lift an already overbright result.
            values = np.arange(SIDE)
            for offset in range(-255, 256):
                ramp = out[(values+offset).clip(0, 255), values, 0]
                regressions += np.count_nonzero(np.diff(ramp) < 0)
        elif i == BATCHES+1:
            neutral = np.count_nonzero((out != src).any(-1))
        else:
            old_y, new_y = (np.abs((v-src) @ Y) for v in (answer, out))
            old_c, new_c = (np.linalg.norm(chroma(v)-chroma(src), axis=-1) for v in (answer, out))
            samples += old_y.size
            worse_y += np.count_nonzero(new_y > old_y+.5)
            worse_chroma += np.count_nonzero(new_c > old_c+.5)
            errors += [old_y.sum(), new_y.sum(), old_c.sum(), new_c.sum()]
    print('GAMUT', label, 'grey=65536 ramps=511', 'samples=', samples, 'range=', bounds,
          'reversals=', regressions, 'worse_luma=', worse_y, 'worse_chroma=', worse_chroma,
          'unchanged_input_edits=', neutral, 'mean_errors=', (errors/samples).tolist(), flush=True)
    return np.array([bounds, regressions, worse_y, worse_chroma, neutral])


if __name__ == '__main__':
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        write_pairs(tmp)
        control = warp.compile_test(tmp, False, Path(sys.argv[1]).resolve())
        red = measure(tmp, control, 'control')
        assert red[1] > 0, 'Expected the earlier compressed-black ramp reversal'
        current = warp.compile_test(tmp, False)
        assert not measure(tmp, current, 'current').any()
