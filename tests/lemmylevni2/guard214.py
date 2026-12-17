"""Lemmylevni 2.1.14: the image guard with HUD or temporal history and no tone/colour, against 2.1.13, bit for bit.

2.1.14 replaces the Blocks pass with Changes when tone and colour are off: the same reduction and division of the
changed-pixel share, without the OKLab means nothing reads then. Both guards run on D3D12 WARP through
tests/goruntu_koruma_warp.cpp over moving sequences (a panning scene with a still HUD, so the masks, the share and the
temporal history all evolve), with partial 16x16 blocks, resets, invalidation, idle frames, temporal toggles, a
smaller active extent and the scene SDR options. Every output frame (RGBA16F) must have the same SHA-256. The full
tone/colour path is checked unchanged in the same way. The WARP time of both builds is printed as software timing
only; it is not a GPU measurement.

  python tests/lemmylevni2/guard214.py [<2.1.13 GoruntuKoruma.h>]   (Windows, MSVC environment, numpy)
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import re
import subprocess
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
AMD = ROOT / 'OptiScaler/dlssnr/amd'
BASE = 'b78b5356fda0624f7f3f0bdeec8029e1e37f2f0c'
BLACK, LIGHT, PRESENT = 512, 1024, 8192


def build(tmp, header, name):
    src = (ROOT / 'tests/goruntu_koruma_warp.cpp').read_text(encoding='utf-8-sig')
    anchor = '    double elapsed = 0;'
    assert src.count(anchor) == 1
    # As arastirma/renk/sahne/warp.py: the scene options only where the product's path allows them.
    src = src.replace(anchor, '''
    const LemmySdr::ScenePath path { true, bool(mode & 2048), bool(mode & 8192), true,
                                     bool(mode & 4096), true, 0, 0, 0 };
    if (path.Allowed())
    {
        s.adaptiveBlack = (mode & 512) != 0;
        s.lightColour = (mode & 1024) != 0;
    }
''' + anchor)
    src = '#include "' + (AMD / 'SceneSdr.h').as_posix() + '"\n' + src
    src = src.replace('../OptiScaler/dlssnr/amd/GoruntuKoruma.h', header.as_posix())
    (tmp / f'{name}.cpp').write_text(src, encoding='utf-8')
    exe = tmp / f'{name}.exe'
    subprocess.run(['cl', '/nologo', '/std:c++20', '/O2', '/EHsc', '/MT', '/utf-8', '/DNOMINMAX', '/I' + str(AMD),
                    f'{name}.cpp', '/Fe:' + str(exe), '/link', 'windowscodecs.lib'], cwd=tmp, check=True,
                   stdout=subprocess.DEVNULL)
    return exe


def scene(w, h, frames, seed):
    """A panning, textured world with a still HUD (text and a bar), a flashing patch and one cut."""
    rng = np.random.default_rng(seed)
    base = rng.integers(0, 256, (h, 3 * w, 3)).astype('f')
    for _ in range(3):  # Soft texture: some blocks change little, some a lot.
        base = (base + np.roll(base, 1, 0) + np.roll(base, 1, 1) + np.roll(base, -1, 1)) / 4
    x = np.arange(3 * w)[None, :]
    base[..., 0] += 40 * np.sin(x / 37.0)
    out = []
    for i in range(frames):
        shift = 0 if i in (4, 5) else 3 * i + (i > 9) * 7  # Two still frames, then a jump.
        f = np.empty((h, w, 4), 'u1')
        f[..., :3] = np.clip(base[:, shift:shift + w], 0, 255)
        if i == 9:
            f[..., :3] = 255 - f[..., :3]  # A cut.
        f[..., 3] = 255
        f[h // 6:h // 6 + 9, 8:w // 3, :3] = 230  # HUD bar
        f[h // 6 + 2:h // 6 + 7:2, 10:w // 3 - 2:3, :3] = 20  # HUD text
        f[-12:-4, -40:-8, :3] = 255 if i % 2 else 0  # A flashing marker.
        nr = f.copy()
        edited = f[..., :3].astype('f') * 0.94 + 9 + rng.normal(0, 1.5, (h, w, 3))
        nr[..., :3] = np.clip(np.rint(edited), 0, 255)
        out.append((f, nr))
    return out


def run(exe, d, w, h, frames, args, mode):
    for p in d.glob('cikis-*'):
        p.unlink()
    r = subprocess.run([exe, d, str(w), str(h), str(frames), *args, str(mode)], cwd=d, capture_output=True,
                       text=True, timeout=900)
    if r.returncode:
        raise SystemExit(f'FAIL {exe.name} {w}x{h} {args} mode={mode}: {r.returncode} {r.stderr.strip()}')
    timing = re.search(r'mean_ms=([0-9.]+)', r.stdout)
    digests = [hashlib.sha256((d / f'cikis-{i:03d}.f16').read_bytes()).hexdigest() for i in range(frames)]
    return digests, float(timing.group(1)) if timing else None


def main():
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        prior = tmp / 'prior.h'
        if len(sys.argv) > 1:
            prior.write_bytes(Path(sys.argv[1]).read_bytes())
        else:
            prior.write_bytes(subprocess.check_output(['git', 'show', BASE + ':OptiScaler/dlssnr/amd/GoruntuKoruma.h'],
                                                      cwd=ROOT))
        before = build(tmp, prior, 'before')
        after = build(tmp, AMD / 'GoruntuKoruma.h', 'after')
        # tone colour hud dither, then mode bits: 2 temporal, 8 halo, 16 reset at frame 3, 32 cycles of temporal
        # toggles, invalidation, idle frames and a smaller active extent; 512/1024 the scene SDR options (allowed on
        # this path; with 8192, an explicit Present, they are requested but not allowed).
        light = [(('0', '0', '1', '0'), m) for m in (0, 2, 8, 10, 16, 32, 34, 2 | BLACK, 2 | LIGHT,
                                                    2 | BLACK | LIGHT | 8, BLACK | LIGHT | PRESENT)]
        light += [(('0', '0', '.5', '1'), m) for m in (0, 2, 40)]
        # Temporal history alone. Not with mode 32: its phase 5 turns temporal off, leaving nothing on, which the
        # harness rejects for both builds.
        light += [(('0', '0', '0', '0'), m) for m in (2, 10)]
        full = [(('.35', '.25', '.4', '1'), m) for m in (0, 2, 10)] + [(('1', '0', '0', '0'), 0), (('0', '1', '1', '0'), 2)]
        # Partial 16x16 blocks at every size; the 720p run keeps a subset so the job stays within its time limit.
        sizes = [(323, 193, 16, 1, None), (643, 367, 12, 2, None), (1280, 720, 8, 3, {0, 2, 34, 2 | BLACK | LIGHT | 8})]
        compared = 0
        for w, h, frames, seed, only in sizes:
            d = tmp / f'{w}x{h}'
            d.mkdir()
            for i, (f, nr) in enumerate(scene(w, h, frames, seed)):
                f.tofile(d / f'giris-{i:03d}.rgba')
                nr.tofile(d / f'nr-{i:03d}.rgba')
            for group, cases in (('HUD/temporal without tone and colour', light), ('tone/colour (unchanged path)', full)):
                for args, mode in cases:
                    if only is not None and mode not in only:
                        continue
                    old, t0 = run(before, d, w, h, frames, args, mode)
                    new, t1 = run(after, d, w, h, frames, args, mode)
                    for i, (a, b) in enumerate(zip(old, new)):
                        if a != b:
                            raise SystemExit(f'FAIL {w}x{h} {group} {args} mode={mode}: frame {i} differs '
                                             f'({a[:16]} vs {b[:16]})')
                    compared += frames
                    timing = f'; WARP software ms/frame {t0:.2f} -> {t1:.2f}' if t0 and t1 and w >= 1280 else ''
                    print(f'PASS {w}x{h} {group} {"/".join(args)} mode={mode}: {frames} frames identical{timing}',
                          flush=True)
        print(f'PASS guard214: {compared} output frames identical to 2.1.13 (RGBA16F SHA-256)')


if __name__ == '__main__':
    main()
