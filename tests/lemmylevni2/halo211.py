"""D3D12 WARP. Moderate-contrast contours and isolated detail, using the shipped guard."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'arastirma/renk/sahne'))
import halo210 as ref
import warp

# Extend the FP16/R11 product path in the 2.1.10 harness to include RGBA8 pre-SR.
SURFACE8 = 256


def trials(mode):
    hdr = mode in (ref.FP16, ref.R11)
    dark, light, lift = (.3125, .5, .09375) if hdr else (72, 100, 18)
    y, x = np.mgrid[-48:48, -64:64]
    centre = (abs(x) < 32) & (abs(y) < 32)
    for normal in [x, -y, x + y, y - x]:
        # Both the lower and higher side of a medium edge can carry the added light.
        for bright in (False, True):
            f = np.ones((*y.shape, 4), '<f2' if hdr else 'u1')
            f[..., :3] = np.where(normal >= 0, light, dark)[..., None]
            if not hdr:
                f[..., 3] = (x + 86) % 255
            contour = normal == (0 if bright else -1)
            nr = f.copy()
            nr[contour, :3] += lift
            yield 'fringe', f, nr, contour & centre
            single = f.copy()
            single[contour & (abs(x) + abs(y) <= 1), :3] += lift
            yield 'glint', f, single, centre
        # True source highlight and a coherent exposure change must both survive.
        f = f.copy()  # The batch still holds the bright-side fringe and glint source.
        f[contour, :3] = .75 if hdr else 176
        nr = f.copy()
        nr[contour, :3] += lift
        yield 'source rim', f, nr, centre
        nr = f.copy()
        nr[..., :3] += lift
        yield 'uniform lift', f, nr, centre


def check(tmp, exe, mode):
    pairs = list(trials(mode))
    for i, (kind, f, nr, mask) in enumerate(pairs):
        if kind == 'fringe':
            assert mask.any() and (nr[mask, :3] > f[mask, :3]).all(), (mode, i, 'expected positive lift')
        (tmp / f'cikis-{i:03d}.f16').unlink(missing_ok=True)
        ref.pixels(f, mode).tofile(tmp / f'giris-{i:03d}.rgba')
        ref.pixels(nr, mode).tofile(tmp / f'nr-{i:03d}.rgba')
    h, w = f.shape[:2]
    subprocess.run([exe, tmp, str(w), str(h), str(len(pairs)), '0', '0', '0', '0', str(mode)],
                   cwd=tmp, check=True, timeout=180)
    worst = 0.
    for i, (kind, f, nr, mask) in enumerate(pairs):
        out = np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(f.shape).astype('f')
        assert np.isfinite(out).all() and mask.any()
        if mode == SURFACE8:
            out = np.rint(out * 255)
        np.testing.assert_array_equal(out[..., 3], nr[..., 3])
        np.testing.assert_array_equal(out[:, -3:], nr[:, -3:])
        if kind == 'fringe':
            src = f[mask, :3].astype('f')
            remaining = (out[mask, :3] - src) / (nr[mask, :3] - src)
            assert remaining.min() >= 0 and remaining.max() < .65, (mode, i, remaining.max())
            worst = max(worst, float(remaining.max()))
        else:
            np.testing.assert_array_equal(out[mask], nr[mask], err_msg=kind)
    print('PASS halo211', mode, '24 surfaces, worst remaining lift', worst, flush=True)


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
