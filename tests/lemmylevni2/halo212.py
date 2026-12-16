"""D3D12 WARP. Moving curved contours, hard-edge particles and real one-pixel details."""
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
    y, x = np.mgrid[-72:72, -104:104]
    image = np.ones((*y.shape, 4), '<f2' if hdr else 'u1')
    if mode != ref.R11:
        image[..., 3] = (x % 8) / 8 if hdr else (x + 120)
    # Soft edges deliberately above display white in linear formats. Different
    # curvatures and sub-pixel shifts exercise directions between the four axes.
    low, high, lift = (1.25, 2., .375) if hdr else (72, 100, 18)
    for i, aspect in enumerate((.8, 1., 1.2, 1.44)):
        d = np.hypot((x + i * 2.3) * aspect, y - i * .7) - 49
        band = abs(d) < 1.25
        for reverse in (False, True):
            f = image.copy()
            f[..., :3] = np.where((d > 0) == reverse, low, high)[..., None]
            nr = f.copy()
            nr[band, :3] += lift
            yield 'curve', f, nr, band
    low, high, wire, lift = (.125, 4., 1.5, .75) if hdr else (20, 176, 96, 42)
    # A one-pixel arc must not be mistaken for a collection of bright points.
    for aspect in (.85, 1.15):
        d = np.hypot((x - .25) * aspect, y - .75) - 50
        band = abs(d) < .5
        for reverse in (False, True):
            f = image.copy()
            f[..., :3] = np.where((d > 0) == reverse, low, high)[..., None]
            nr = f.copy()
            nr[band, :3] += lift
            yield 'thin', f, nr, band
    # A wire is actually present in the input. It is dimmer than the sky
    # but locally brighter than its backdrop, or darker on the other side.
    for across, along in ((x, y), (-y, x), (x + y, x - y), (y - x, x + y)):
        scene = image.copy()
        scene[..., :3] = np.where(across >= 0, high, low)[..., None]
        for offset in (-3, 2):
            line = (across == offset) & (abs(along) < 54)
            f = scene.copy()
            f[line, :3] = wire
            nr = f.copy()
            nr[line, :3] += lift
            yield 'wire', f, nr, line
        for pos in (-9, 0, 7):
            spot = across ** 2 + (along - pos) ** 2 <= 2
            nr = scene.copy()
            nr[spot, :3] += lift
            yield 'particle', scene, nr, spot
        # A specular peak is brighter than both sides, even before the edit.
        rim = (across == -1) & (abs(along) < 50)
        f = scene.copy()
        f[rim, :3] = 12. if hdr else 208
        nr = f.copy()
        nr[rim, :3] += lift
        yield 'highlight', f, nr, rim


def check(tmp, exe, mode):
    pairs = list(trials(mode))
    for i, (_, f, nr, mask) in enumerate(pairs):
        assert mask.any() and (nr[mask, :3] > f[mask, :3]).all()
        (tmp / f'cikis-{i:03d}.f16').unlink(missing_ok=True)
        ref.pixels(f, mode).tofile(tmp / f'giris-{i:03d}.rgba')
        ref.pixels(nr, mode).tofile(tmp / f'nr-{i:03d}.rgba')
    h, w = f.shape[:2]
    subprocess.run([exe, tmp, str(w), str(h), str(len(pairs)), '0', '0', '0', '0', str(mode)],
                   cwd=tmp, check=True, timeout=180)
    residuals, thin = [], []
    for i, (kind, f, nr, mask) in enumerate(pairs):
        out = np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(f.shape).astype('f')
        assert np.isfinite(out).all()
        if mode == SURFACE8:
            out = np.rint(out * 255)
        np.testing.assert_array_equal(out[..., 3], nr[..., 3])
        np.testing.assert_array_equal(out[~mask], nr[~mask])
        if kind in ('curve', 'thin'):
            src = f[mask, :3].astype('f')
            remaining = (out[mask, :3] - src) / (nr[mask, :3] - src)
            assert remaining.min() >= 0 and remaining.max() <= 1, (mode, i)
            (thin if kind == 'thin' else residuals).append(float(remaining.mean()))
        else:
            np.testing.assert_array_equal(out[mask], nr[mask], err_msg=f'{mode} {i} {kind}')
    assert max(residuals) < .65, (mode, residuals)
    assert max(thin) < .12, (mode, thin)
    print('PASS halo212', mode, len(pairs), 'surfaces, mean curve residual', np.mean(residuals),
          'worst mean', max(residuals), 'thin worst mean', max(thin), flush=True)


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
