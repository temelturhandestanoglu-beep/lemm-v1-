"""D3D12 WARP. Synthetic pre-SR float surfaces and the separate SDR halo path."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import warp

SDR, FP16, R11 = 8, 64, 128


def harness():
    src = (warp.ROOT / 'tests/goruntu_koruma_warp.cpp').read_text(encoding='utf-8-sig')
    start = src.index('    auto frame = g.Texture(')
    end = src.index('    D3D12_PLACED_SUBRESOURCE_FOOTPRINT', start)
    src = src[:start] + '''
    const bool surface = mode == 64 || mode == 128;
    const UINT bytes = mode == 64 ? 8 : 4;
    const auto fmt = mode == 64 ? DXGI_FORMAT_R16G16B16A16_FLOAT :
                     mode == 128 ? DXGI_FORMAT_R11G11B10_FLOAT : DXGI_FORMAT_R8G8B8A8_UNORM;
    auto frame = g.Texture(w, h, fmt);
    auto answer = g.Texture(w, h, fmt);
''' + src[end:]
    for old, new in [('size_t(w) * h * 4', 'size_t(w) * h * bytes'),
                     ('size_t(y) * w * 4, w * 4', 'size_t(y) * w * bytes, w * bytes')]:
        assert src.count(old) == 2
        src = src.replace(old, new)
    start = src.index('            // Each previous submission')
    end = src.index('        catch (', start)
    src = src[:start] + '''
            if (surface)
            {
                AmdPreSr::Frame f {};
                f.colour = frame.Get();
                f.colourState = readState;
                f.width = w - 3;
                f.height = h;
                if (guard.RecordSurface(g.cmd.Get(), f, answer.Get(), 3u) != answer.Get())
                    return 42; // PQ
                f.terminalImage = true;
                if (guard.RecordSurface(g.cmd.Get(), f, answer.Get(), 0u) != answer.Get())
                    return 43; // potentially delayed
                f.terminalImage = false;
                f.width = w + 1;
                if (guard.RecordSurface(g.cmd.Get(), f, answer.Get(), 0u) != answer.Get())
                    return 44;
                f.width = w - 3;
                f.afterUpscale = i == 1;
                result = guard.RecordSurface(g.cmd.Get(), f, answer.Get(), 0u);
            }
            else
                result = guard.Record(g.cmd.Get(), frame.Get(), answer.Get(), w, h, s, i == 0, false);
            if (!result || result->GetDesc().Format != DXGI_FORMAT_R16G16B16A16_FLOAT ||
                result->GetDesc().Width != w || result->GetDesc().Height != h)
                return 41;
        }
''' + src[end:]
    state = 'const auto resultState = '
    assert src.count(state) == 1
    defines = '#define LEMMY_GUARD_DXBC 1\n#define LEMMY_VERIFY_GUARD_DXBC 1\n'
    return defines + src.replace(state, state + 'surface ? readState : ')


def pair(mode, reverse):
    hdr = mode != SDR
    h, w = (960, 1708) if hdr else (144, 256)
    y, x = h//2, w//2
    f = np.ones((h, w, 4), '<f2' if hdr else 'u1')
    dark, light = ([.0625, .125, .25], [2, 1.5, 1]) if hdr else ([16, 32, 48], [136, 120, 104])
    f[:y, :, :3], f[y:, :, :3] = (dark, light) if reverse else (light, dark)
    f[y, x:3*w//4, :3] = [4, 3, 2] if hdr else [210, 190, 170]  # Real highlight.
    if hdr:
        f[:, -16:, :3] = dark
        # The unchanged bright last pixel creates a false edge if the shader samples the padding.
        f[:, -3:, :3] = [[8, 6, 4], [8, 6, 4], [7, 8, 9]]
    nr = f.copy()
    nr[y, :x, :3] += np.array([.5, .25, .125] if hdr else [80, 48, 24], dtype=f.dtype)
    nr[y, x:3*w//4, :3] = [5, 4, 3] if hdr else [235, 220, 200]
    nr[:, 3*w//4:-16, :3] = [1, .25, .5] if hdr else [145, 65, 98]  # Intentional colour.
    if hdr:
        nr[:, -4, :3] = [.75, .5, .25]
        nr[:, -3:, :3] = [[2, 4, 6], [1, 3, 5], [7, 8, 9]]
    if mode != R11:
        nr[..., 3] = (np.arange(w) % 4)/4 if hdr else np.arange(w)
    return f, nr


def pixels(a, mode):
    if mode != R11:
        return a
    # All samples exactly representable. R11/G11/B10 share the FP16 exponent.
    u = a[..., :3].view('<u2').astype('<u4')
    assert not (u & [15, 15, 31]).any() and (a >= 0).all()
    r, g, b = u.transpose(2, 0, 1)
    return (r >> 4) | ((g >> 4) << 11) | ((b >> 5) << 22)


def judge(out, f, nr, mode, i):
    """One picture of pair(): also read by the CPU look at the rule (tests/lemmylevni2/outline223.py)."""
    h, w = f.shape[:2]
    y, x = h//2, w//2
    assert np.isfinite(out).all()
    np.testing.assert_array_equal(out[..., 3], nr[..., 3])
    if mode != SDR:
        np.testing.assert_array_equal(out[:, -4:], nr[:, -4:])
    for region in [np.s_[y, x+3:3*w//4-3], np.s_[:, 3*w//4+3:-19], np.s_[y-2:y, :x-3],
                   np.s_[y+1:y+3, :x-3]]:
        np.testing.assert_allclose(out[region], nr[region], atol=1 if mode == SDR else 0, rtol=0)
    line = np.s_[y, :x-3, :3]
    frac = (out[line].astype('f') - f[line]) / (nr[line].astype('f') - f[line])
    assert (frac >= 0).all() and (frac < .3).all(), (mode, i, frac.min(), frac.max())
    assert np.ptp(frac, axis=1).max() < (.04 if mode == SDR else .01), 'unequal RGB retraction'


def check(tmp, exe, mode):
    for i in range(3):
        f, nr = pair(mode, i == 1)
        (tmp / f'cikis-{i:03d}.f16').unlink(missing_ok=True)
        pixels(f, mode).tofile(tmp / f'giris-{i:03d}.rgba')
        pixels(nr, mode).tofile(tmp / f'nr-{i:03d}.rgba')
    h, w = f.shape[:2]
    subprocess.run([exe, tmp, str(w), str(h), '3', '0', '0', '0', '0', str(mode)],
                   cwd=tmp, check=True, timeout=180)
    for i in range(3):
        f, nr = pair(mode, i == 1)
        out = np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(h, w, 4)
        if mode == SDR:
            out = np.rint(out.astype('f') * 255)
        judge(out, f, nr, mode, i)
        if i == 0:
            first = out
        elif i == 2:
            np.testing.assert_array_equal(first, out)
    print('PASS halo210', mode, 'dark/light/dark, real line, colour, alpha', flush=True)


def helmet(mode, wide, bright_sky):
    # The rim is part of the game. The added curved band is only in the NR input to the guard.
    y, x = np.mgrid[:192, :320]
    d = np.hypot((x-160)*1.1, y-102)-75
    hdr = mode != SDR
    f = np.ones((192, 320, 4), '<f2' if hdr else 'u1')
    f[..., 3] = .75 if hdr else 137
    light, dark = (1., .125) if hdr else (160, 32)
    f[..., :3] = np.where((d > 0) == bright_sky, light, dark)[..., None]
    visor = (d < -14) & (y > 83) & (y < 112)
    rim = (d < -7) & (d >= -9) & (y < 70)
    f[visor, :3] = .03125 if hdr else 8
    f[rim, :3] = 4 if hdr else 221
    nr = f.copy()
    if wide:
        # 12-pixel falloff on the darker side of the curved edge.
        t = -d if bright_sky else d
        strip = (t > 0) & (t < 12)
        lift = np.rint(12-t[strip]) * (.03125 if hdr else 3)
        nr[strip, :3] += lift[:, None].astype(f.dtype)
        line = (t > 0) & (t < 6) & (y < 79)
    else:
        line = (np.abs(d) < 1.25) & (y < 79)
        nr[line, :3] += .375 if hdr else 46
    nr[rim, :3] = 5 if hdr else 240
    nr[visor, :3] = .0625 if hdr else 12
    return f, nr, line, rim | visor


def check_helmet(tmp, exe, mode):
    tests = [helmet(mode, wide, sky) for wide in (False, True) for sky in (False, True)]
    for i, (f, nr, _, _) in enumerate(tests):
        (tmp / f'cikis-{i:03d}.f16').unlink(missing_ok=True)
        f.tofile(tmp / f'giris-{i:03d}.rgba')
        nr.tofile(tmp / f'nr-{i:03d}.rgba')
    subprocess.run([exe, tmp, '320', '192', '4', '0', '0', '0', '0', str(mode)],
                   cwd=tmp, check=True, timeout=180)
    for i, (f, nr, line, protected) in enumerate(tests):
        out = np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(f.shape).astype('f')
        if mode == SDR:
            out = np.rint(out * 255)
        np.testing.assert_array_equal(out[..., 3], nr[..., 3])
        np.testing.assert_allclose(out[protected], nr[protected], rtol=0, atol=1 if mode == SDR else 0)
        actual = out[line, 0] - f[line, 0].astype('f')
        added = nr[line, 0].astype('f') - f[line, 0].astype('f')
        assert actual.min() >= 0 and actual.mean() < .78 * added.mean(), (mode, i, actual.mean(), added.mean())
        print('PASS helmet', mode, i, 'mean excess', added.mean(), 'to', actual.mean(), flush=True)


def check_hud_history(tmp, exe):
    # A moving background builds the HUD mask. The fixed stripe starts with a bright NR edit.
    # After full protection, temporal filtering must not add any of that edit back.
    h, w, frames = 25, 40, 12
    for i in range(frames):
        frame = np.full((h, w, 4), 255, 'u1')
        frame[..., :3] = 135 if i % 2 else 65
        frame[:, 17:, :3] = 205 if i % 2 else 225
        frame[8:19, 23:32, :3] = 22
        frame[10:17, 27, :3] = 194
        nr = frame.copy()
        nr[10:17, 27, :3] = 254
        (tmp / f'cikis-{i:03d}.f16').unlink(missing_ok=True)
        frame.tofile(tmp / f'giris-{i:03d}.rgba')
        nr.tofile(tmp / f'nr-{i:03d}.rgba')
    subprocess.run([exe, tmp, str(w), str(h), str(frames), '0', '0', '1', '0', str(SDR | 2)],
                   cwd=tmp, check=True, timeout=180)
    for i in range(8, frames):
        out = np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(h, w, 4)
        np.testing.assert_allclose(out[13, 27, :3].astype('f') * 255, 194, atol=.25, rtol=0)
    print('PASS protected HUD with temporal history and halo guard', flush=True)


if __name__ == '__main__':
    with TemporaryDirectory() as folder:
        temp = Path(folder)
        subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                        warp.ROOT / 'tools/gen_nr_guard.ps1', '-OutputDirectory', temp], check=True, timeout=90)
        (temp / 'tests').mkdir()
        (temp / 'tests/goruntu_koruma_warp.cpp').write_text(harness(), encoding='utf-8')
        with patch.object(warp, 'ROOT', temp):  # Compile the adapted harness against the product header.
            runner = warp.compile_test(temp, False)
        for flag in (FP16, R11, SDR):
            check(temp, runner, flag)
        for flag in (FP16, SDR):
            check_helmet(temp, runner, flag)
        check_hud_history(temp, runner)
        # Exercise the fifth variant (LEMMY_SCENE_SDR) on the same 8-bit input.
        subprocess.run([runner, temp, '40', '25', '2', '0', '0', '0', '0', str(SDR | warp.BLACK)],
                       cwd=temp, check=True, timeout=180)
        # The match alone runs its seven programs (ToneMatch.h). No other effect can hide a failure.
        subprocess.run([runner, temp, '40', '25', '2', '0', '0', '0', '0', '0', '1'],
                       cwd=temp, check=True, timeout=180)
        print('PASS embedded guard bytecode matches D3DCompile for all six guard and seven match programs', flush=True)
