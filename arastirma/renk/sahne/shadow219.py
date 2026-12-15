"""Compare two actual WARP image guards on controlled dark SDR lifts/crushes and moving detail."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import warp

W, H, N = 384, 224, 12
BLACK, LIGHT = warp.BLACK, warp.LIGHT
Y = warp.Y.astype('d')
BANDS = {'lift': np.s_[4:76, 4:188], 'crush': np.s_[4:76, 196:380], 'mixed': np.s_[84:140, 4:380]}


def sample(k):
    # Construct an expected image including extra fine NR detail. It must survive correction.
    y, x = np.mgrid[:H, :W]
    pan = 2*min(k, N-k)
    t = x-pan
    game = np.where(x < 192, 10, 24)
    detail = np.where((t+y) % 2, 1, -1)
    shift = np.where(x < 192, 20, -20)
    # Independent, nonconstant shadow field and a second amplitude distribution.
    band = (y >= 80) & (y < 144)
    game[band] = np.rint(24+14*np.sin(t/36+y/8)+5*np.cos(t/17-y/9))[band]
    shift[band] = np.rint(17*np.sin(t/23-y/41)+7*np.cos(t/13+y/11))[band]
    # Preserve HUD strokes, a translating one-pixel silhouette, a neutral field and a mild lift.
    fence = (y >= 144) & (y < 184)
    leaf = ((t+np.rint(4*np.sin(y/5))) % 13 == 0) | ((t-y) % 29 == 0)
    game[fence] = np.where(leaf, 19, 185)[fence]
    shift[fence] = np.where(leaf, 23, -6)[fence]
    game[184:204] = np.where(y[184:204] % 3, 12, 246)
    game[204:] = 14
    shift[184:] = 0
    shift[204:, :192] = 6
    detail[144:] = 0

    def rgba(v):
        out = np.empty((H, W, 4), 'u1')
        out[..., :3] = np.clip(v, 0, 255)[..., None]
        out[..., 3] = x % 256
        return out

    return rgba(game), rgba(game+detail+shift), rgba(game+detail)


def compare_before_after(run, pairs):
    def measure(out):
        errors = {key: [] for key in BANDS}
        for i, image in enumerate(out):
            _, nr, target = pairs[i]
            assert np.array_equal(image[..., 3], nr[..., 3])
            diff = np.abs((image[..., :3].astype('d') - target[..., :3]) @ Y)
            for key, roi in BANDS.items():
                errors[key].append(diff[roi].mean())
        return {key: np.asarray(seq) for key, seq in errors.items()}

    for mode in [8, LIGHT, BLACK, BLACK | LIGHT, BLACK | 4 | 8]:
        before, after = run(0, mode), run(1, mode)
        if not mode & BLACK:
            assert np.array_equal(before, after), ('black guard disabled', mode)
            continue
        a, b = measure(before), measure(after)
        for key in BANDS:
            factor = .85 if key != 'mixed' else .97
            assert (b[key] < factor*a[key]).all(), (mode, key, a[key], b[key])
            print('SHADOW219', mode, key, 'MAE codes %.4f -> %.4f' % (a[key].mean(), b[key].mean()), flush=True)
        # Moving thin branches and their borders, HUD, mild and neutral patches must match the old output.
        assert np.array_equal(before[:, 147:, :, :], after[:, 147:, :, :]), mode
        # Constant added fine detail on the flat field. Compare adjacent differences, not merely the mean.
        for roi in (BANDS['lift'], BANDS['crush']):
            crop = (slice(None), *roi, 0)
            actual = after[crop].astype('f')
            target = np.stack([t[roi][..., 0] for _, _, t in pairs]).astype('f')
            assert np.array_equal(np.diff(actual, axis=2), np.diff(target, axis=2)), ('detail', mode)
    print('PASS SHADOW219 disabled/HUD/moving edges/mild shadows/neutral/fine texture/alpha')


def main(header):
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        pairs = [sample(k) for k in range(N)]
        for i, (frame, answer, _) in enumerate(pairs):
            frame.tofile(tmp / f'giris-{i:03d}.rgba')
            answer.tofile(tmp / f'nr-{i:03d}.rgba')
        # Both headers implement the existing scene options, unlike the 2.1.3 regression baseline.
        before = warp.compile_test(tmp, False, header).rename(tmp / 'v218.exe')
        after = warp.compile_test(tmp, False)

        def run(which, mode):
            exe = (before, after)[which]
            subprocess.run([exe, tmp, str(W), str(H), str(N), '0', '0', '0', '0', str(mode)],
                           cwd=tmp, timeout=240, check=True, stdout=subprocess.DEVNULL)
            out = np.stack([np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(H, W, 4) for i in range(N)])
            assert np.isfinite(out).all()
            return np.rint(255*out.astype('f')).clip(0, 255).astype('u1')

        compare_before_after(run, pairs)


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
