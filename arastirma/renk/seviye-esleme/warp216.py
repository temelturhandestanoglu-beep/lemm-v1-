"""2.1.16 tone and colour match on D3D12 WARP against its CPU reference (gpu_ref.py). Windows, MSVC, numpy only.

tests/goruntu_koruma_warp.cpp runs GoruntuKoruma.h (the product header) frame by frame on synthetic moving scenes
with an NR-like answer (crushed black floor, darker mid tones and highlights, faded colour, sharpened detail):

- strength 100 % and 50 %, an even and an odd size, four panning frames each (the first starts the cells): every
  output channel within one FP16 step of gpu_ref.level_match_sequence (the guard writes FP16; WARP's conversion
  truncates, so up to one step is expected, ~0.12/255 near white) and never more than 1/255;
- the match asked for together with both retired scene steps gives the same bytes as the match alone;
- with the halo step, and through the harness's extent change, invalidation and idle frames: finite, alpha kept.

The time printed is WARP's (software on the CPU), not a GPU measurement.

  python -X utf8 -I -B arastirma/renk/seviye-esleme/warp216.py
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
AMD = ROOT / 'OptiScaler/dlssnr/amd'
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu_ref  # noqa: E402

FRAMES = 4
STEP = (1, 3)   # pixels per frame (y, x)


def compile_harness(tmp):
    src = (ROOT / 'tests/goruntu_koruma_warp.cpp').read_text(encoding='utf-8-sig')
    src = src.replace('../OptiScaler/dlssnr/amd/GoruntuKoruma.h', (AMD / 'GoruntuKoruma.h').as_posix())
    (tmp / 'run.cpp').write_text(src, encoding='utf-8')
    exe = tmp / 'match.exe'
    subprocess.run(['cl', '/nologo', '/std:c++20', '/O2', '/EHsc', '/MT', '/utf-8', '/DNOMINMAX', '/I' + str(AMD),
                    'run.cpp', '/Fe:' + str(exe), '/link', 'windowscodecs.lib'], cwd=tmp, check=True,
                   stdout=subprocess.DEVNULL)
    return exe


def box3(x):
    p = np.pad(x, ((1, 1), (1, 1), (0, 0)), mode='edge')
    h, w = x.shape[:2]
    return sum(p[j:j + h, i:i + w] for j in range(3) for i in range(3)) / 9


def canvas(h, w, seed):
    """A scene with a raised black floor (~24 codes), flat and textured areas, colour patches and hard edges."""
    rng = np.random.default_rng(seed)
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    base = .5 + .35 * np.sin(5 * x + 2 * y) * np.cos(3 * y - x)
    noise = rng.standard_normal((h // 8 + 2, w // 8 + 2)).astype(np.float32)
    texture = np.kron(noise, np.ones((8, 8), np.float32))[:h, :w]
    texture = box3(texture[..., None])[..., 0] * .05
    lum = np.clip(base + texture * (x > .45), 0, 1)
    lum = np.where((y > .62) & (x < .4), .02 + .01 * np.sin(40 * x), lum)        # a dark flat area
    lum = np.where((y < .25) & (x > .7), .93 - .2 * y, lum)                         # a bright sky-like area
    tint = np.stack([1 + .25 * np.sin(4 * x + 1) * (y < .5), np.ones_like(x * y),
                     1 + .3 * np.cos(3 * y + 2 * x)], -1)
    rgb = np.clip(lum[..., None] * tint, 0, 1)
    rgb[(y > .3) & (y < .34) & (x > .1) & (x < .9)] = [.9, .85, .2]                # a hard bright edge
    return (24 / 255 + (1 - 24 / 255) * rgb).astype(np.float32)


def nr_like(src):
    """Crushed black floor, darker mid tones and highlights, chroma x0.85, sharpened detail (radius 1)."""
    lin = gpu_ref.s2l(src)
    L = gpu_ref.lab(lin)
    code = src @ np.array([.2126, .7152, .0722], np.float32) * 255
    shift = -8 * np.clip(1 - (code - 24) / 10, 0, 1) - 5 * np.clip((code - 40) / 40, 0, 1) * np.clip((200 - code) / 60, 0, 1)
    shift -= 9 * np.clip((code - 190) / 40, 0, 1)
    L[..., 0] += shift / 255 * .6
    L[..., 1:] *= .85
    out = gpu_ref.l2s(np.clip(gpu_ref.unlab(L), 0, 1))
    out = np.clip(out + .5 * (out - box3(out)), 0, 1)
    return out.astype(np.float32)


def sequence(h, w, seed):
    big = canvas(h + STEP[0] * FRAMES + 8, w + STEP[1] * FRAMES + 8, seed)
    pairs = []
    for t in range(FRAMES):
        src = big[4 + STEP[0] * t:4 + STEP[0] * t + h, 4 + STEP[1] * t:4 + STEP[1] * t + w]
        f8 = np.rint(src * 255).astype(np.uint8)
        a8 = np.rint(nr_like(f8.astype(np.float32) / 255) * 255).astype(np.uint8)
        pairs.append((f8, a8))
    return pairs


def run(exe, tmp, w, h, mode, strength):
    for k in range(FRAMES):
        (tmp / f'cikis-{k:03d}.f16').unlink(missing_ok=True)
    subprocess.run([str(exe), str(tmp), str(w), str(h), str(FRAMES), '0', '0', '0', '0', str(mode), str(strength)],
                   cwd=tmp, check=True, timeout=900, stdout=subprocess.DEVNULL)
    return [np.fromfile(tmp / f'cikis-{k:03d}.f16', '<f2').reshape(h, w, 4).astype(np.float32) for k in range(FRAMES)]


def main():
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        exe = compile_harness(tmp)
        for (w, h), seed in (((643, 367), 5), ((2560, 1440), 7)):
            pairs = sequence(h, w, seed)
            for k, (f8, a8) in enumerate(pairs):
                alpha = ((np.arange(h)[:, None] + np.arange(w)[None, :]) % 256).astype(np.uint8)
                for name, img in (('giris', f8), ('nr', a8)):
                    rgba = np.dstack([img, alpha])
                    rgba.tofile(tmp / f'{name}-{k:03d}.rgba')
            frames = [(f.astype(np.float32) / 255, a.astype(np.float32) / 255) for f, a in pairs]
            for strength in (1.0, .5):
                out = run(exe, tmp, w, h, 0, strength)
                ref = gpu_ref.level_match_sequence(frames, round(strength * 1024) / 1024)
                for k in range(FRAMES):
                    assert np.isfinite(out[k]).all()
                    alpha = ((np.arange(h)[:, None] + np.arange(w)[None, :]) % 256)
                    assert np.array_equal(np.rint(out[k][..., 3] * 255).astype(int), alpha), (w, h, k)
                    d = np.abs(out[k][..., :3] - ref[k])
                    # One FP16 step at the reference's magnitude (normal range; 2^-24 below it), plus float slack.
                    mag = np.maximum(np.abs(ref[k]), 2.0 ** -14)
                    step = 2.0 ** (np.floor(np.log2(mag)) - 10)
                    steps = d / (step * 1.01 + 1e-5)
                    moved = np.abs(ref[k] - frames[k][1]).mean() * 255
                    print(f'MATCH {w}x{h} strength {strength:.2f} frame {k}: max {d.max() * 255:.4f} mean '
                          f'{d.mean() * 255:.5f} codes, at most {steps.max():.3f} FP16 steps; the match moved NR by '
                          f'{moved:.3f} codes on average', flush=True)
                    assert steps.max() <= 1 and d.max() * 255 <= 1.0, (w, h, strength, k, steps.max(), d.max())
                    assert moved > (.5 if strength == 1.0 else .25), moved
                if strength == 1.0:
                    alone = [o.tobytes() for o in out]
            replaced = run(exe, tmp, w, h, 65536, 1.0)
            assert [o.tobytes() for o in replaced] == alone, 'the retired scene steps changed the match output'
            print(f'PASS {w}x{h}: the match replaces adaptive black and highlights (same bytes)', flush=True)
            for mode in (8, 32 | 2):
                for o in run(exe, tmp, w, h, mode, 1.0):
                    assert np.isfinite(o).all()
            print(f'PASS {w}x{h}: with halo, and through extent changes, invalidation and idle frames', flush=True)
    print('PASS 2.1.16 tone and colour match: WARP equals the CPU reference')


if __name__ == '__main__':
    main()
