"""Exercise one-pixel high-contrast curves and short glints with the shipped DXBC on WARP."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from halo211 import SURFACE8, ref, warp


def trials(mode):
    hdr = mode in (ref.FP16, ref.R11)
    low, high, lift = (.125, 4., .75) if hdr else (20, 176, 42)
    y, x = np.mgrid[-105:105, -129:129]
    f = np.ones((*x.shape, 4), '<f2' if hdr else 'u1')
    if mode != ref.R11:
        f[..., 3] = (x % 8) / 8 if hdr else (x + 129) % 256
    # Same 48 profiles as the measured 2.1.12 regression. Preserve three columns of padding.
    for i, aspect in enumerate((.78, .96, 1., 1.2)):
        for radius in range(51, 87, 7):
            d = np.hypot((x - .2*i)*aspect, y - .04*radius) - radius
            arc = abs(d) < .5
            for flip in (False, True):
                f[..., :3] = np.where((d > 0) == flip, high, low)[..., None]
                nr = f.copy()
                nr[arc, :3] += lift
                yield f, nr, arc
        # Sparse, short sparkles at many angles, including near-axis and near-diagonal edges.
        # None of these touches another. The contour must not erase them.
        for axis in (x, y):
            for point in (-37, 3, 31):
                f[..., :3] = np.where(d > 0, high, low)[..., None]
                nr = f.copy()
                spots = (abs(axis - point) <= 1) & (abs(d) < .75)
                assert spots.any()
                nr[spots, :3] += lift
                yield f, nr, None


def check(tmp, exe, mode):
    for i, (f, nr, arc) in enumerate(trials(mode)):
        (tmp / f'cikis-{i:03d}.f16').unlink(missing_ok=True)
        ref.pixels(f, mode).tofile(tmp / f'giris-{i:03d}.rgba')
        ref.pixels(nr, mode).tofile(tmp / f'nr-{i:03d}.rgba')
    h, w = f.shape[:2]
    subprocess.run([exe, tmp, str(w), str(h), str(i+1), '0', '0', '0', '0', str(mode)],
                   cwd=tmp, check=True, timeout=180)
    ratios, untouched = [], 0
    for i, (f, nr, arc) in enumerate(trials(mode)):
        out = np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(f.shape).astype('f')
        if mode == SURFACE8:
            out = np.rint(out * 255)
        if arc is None:
            np.testing.assert_array_equal(out, nr, err_msg=f'glint {mode} {i}')
            continue
        np.testing.assert_array_equal(out[..., 3], nr[..., 3])
        np.testing.assert_array_equal(out[~arc], nr[~arc])
        src = f[arc, :3].astype('f')
        remaining = (out[arc, :3] - src) / (nr[arc, :3] - src)
        assert remaining.min() >= 0 and remaining.max() <= 1, (mode, i)
        ratios.append(float(remaining.mean()))
        untouched += np.count_nonzero(remaining[:, 0] == 1)
    print('halo213 mode', mode, 'arcs', len(ratios), 'mean residual', np.mean(ratios),
          'missed pixels', untouched, flush=True)
    assert len(ratios) == 48 and i+1 == 72
    assert untouched == 0 and np.mean(ratios) < .058
    print('PASS halo213 curved details and sparkles', mode, flush=True)


if __name__ == '__main__':
    with TemporaryDirectory() as folder:
        temp = Path(folder)
        subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                        warp.ROOT / 'tools/gen_nr_guard.ps1', '-OutputDirectory', temp], check=True, timeout=90)
        (temp / 'tests').mkdir()
        harness = ref.harness().replace('const bool surface = mode == 64', 'const bool surface = mode == 256 || mode == 64')
        assert 'const bool surface = mode == 256' in harness
        (temp / 'tests/goruntu_koruma_warp.cpp').write_text(harness, encoding='utf-8')
        with patch.object(warp, 'ROOT', temp):
            runner = warp.compile_test(temp, False)
        for flag in (ref.FP16, ref.R11, SURFACE8):
            check(temp, runner, flag)
