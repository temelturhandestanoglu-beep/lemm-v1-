"""Compare two actual WARP image guards on controlled dark SDR lifts/crushes and moving detail.

The earlier guard is read with today's halo rule in the place of its own (tests/lemmylevni2/halo_rule223.py)."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import warp
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'tests/lemmylevni2'))
from halo_rule223 import with_rule

W, H, N = 320, 180, 24
BLACK, LIGHT = warp.BLACK, warp.LIGHT
Y = np.asarray(warp.Y, dtype=float)


def sample(k):
    # Uncorrelated colour texture above. Below it, two moving wire grids with
    # opposite contrast and an unshifted HUD strip. Preserve alpha throughout.
    rng = np.random.default_rng(635981 + k)
    y, x = np.mgrid[:H, :W]
    fx, fy, gx, gy = rng.uniform(.015, .15, 4)
    game = 30 + 11*np.sin(fx*x + gy*y) + 9*np.sin(fy*y - gx*x) + rng.normal(0, 1.5, (H, W))
    detail = 2.5*np.cos(2.7*x + .3*y) + rng.normal(0, .25, (H, W))
    shift = (1 if k % 2 else -1)*(17 + 9*np.cos(fx*.5*x)*np.sin(gy*y))
    hue = np.broadcast_to(rng.integers(-6, 7, 3), (H, W, 3)).copy()
    hue[80:] = 0
    u = x - 2*(N//2 - abs(k - N//2))
    dark = 29 + 10*np.cos(u/17 + y/11) + 5*np.sin(u/30 - y/18)
    wire = ((u + 2*y) % 27 == 0) | ((u - y) % 37 == 0)
    game[80:128] = np.where(wire, 224, dark)[80:128]
    game[128:160] = np.where(wire, dark, 224)[128:160]
    detail[80:160] = np.where(wire, 0, 2*np.sin(2*y + u*1.4))[80:160]
    shift[80:160] = (18 + 6*np.cos(u/27 + y/9) + 1.6*np.cos(k*.17))[80:160]
    game[160:] = np.where(y[160:] % 3, 14, 235)
    detail[160:] = shift[160:] = 0

    def rgba(v):
        out = np.empty((H, W, 4), 'u1')
        out[..., :3] = np.rint(v[..., None] + hue).clip(0, 255)
        out[..., 3] = x % 256
        return out

    return rgba(game), rgba(game + detail + shift), rgba(game + detail)


def compare_before_after(run, pairs):
    game, nr, target = (np.stack(group) for group in zip(*pairs))

    def measure(out):
        error = ((out[..., :3].astype(float) - target[..., :3]) @ Y)
        e = error[:, :76]
        clean = (nr[:, :76, :, :3] > 3).all(-1)
        detail = np.abs(np.diff(e, axis=2))[clean[..., 1:] & clean[..., :-1]]
        fence = error[:, 83:125]
        return np.array([np.abs(e).mean(), detail.mean(), np.abs(np.diff(fence, axis=0)).mean(),
                         np.abs(np.diff(fence, axis=2)).mean()])

    for mode in [8, LIGHT, BLACK, BLACK | LIGHT, BLACK | 8]:
        before, after = run(0, mode), run(1, mode)
        assert np.array_equal(nr[..., 3], after[..., 3])
        if not mode & BLACK:
            assert np.array_equal(before, after), ('black guard disabled', mode)
            continue
        a, b = measure(before), measure(after)
        print('SHADOW219', mode, 'luma/detail/wire-time/wire-space', a, '->', b, flush=True)
        assert b[0] < a[0] and b[1] < .98*a[1], (mode, a, b)
        # A ten-code cap reduced luma error but introduced a moving halo.
        # Allow only 0.005 of one 8-bit code of aggregate numerical variation.
        assert (b[2:] <= a[2:] + .005).all(), (mode, a, b)
        assert np.array_equal(before[:, 132:], after[:, 132:]), ('reverse grid / HUD', mode)
        bright = (game[..., 0] == 224)
        assert np.array_equal(before[bright], after[bright]), ('wire colour', mode)
    # Compare the removed stack using the unmodified 2.1.8 header only.
    adaptive = measure(run(1, BLACK))
    legacy = measure(run(0, 4))
    stacked = measure(run(0, BLACK | 4))
    print('SHADOW219 retired/stacked/current', legacy, stacked, adaptive, flush=True)
    assert adaptive[0] < legacy[0] and adaptive[1] < stacked[1] and adaptive[2] < stacked[2]
    print('PASS SHADOW219 disabled/HUD/alpha/moving wires/dark texture')


def main(header):
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        pairs = [sample(k) for k in range(N)]
        for i, (frame, answer, _) in enumerate(pairs):
            frame.tofile(tmp / f'giris-{i:03d}.rgba')
            answer.tofile(tmp / f'nr-{i:03d}.rgba')
        # Both headers implement the existing scene options, unlike the 2.1.3 regression baseline.
        earlier = tmp / 'earlier.h'
        earlier.write_text(with_rule(header.read_text(encoding='utf-8-sig')), encoding='utf-8')
        before = warp.compile_test(tmp, False, earlier).rename(tmp / 'v218.exe')
        after = warp.compile_test(tmp, False)

        def run(which, mode):
            exe = (before, after)[which]
            subprocess.run([exe, tmp, str(W), str(H), str(N), '0', '0', '0', '0', str(mode)],
                           cwd=tmp, timeout=240, check=True, stdout=subprocess.DEVNULL)
            out = np.stack([np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(H, W, 4) for i in range(N)])
            assert np.isfinite(out).all()
            return np.rint(255*out.astype('f')).clip(0, 255).astype('u1')

        compare_before_after(run, pairs)
        # The finer block grid erases part of a real 16-pixel-period NR detail.
        # Also exercise the tone-only path with the unused Share dispatch removed.
        frame = np.full((H, W, 4), 104, 'u1')
        frame[..., 3] = 255
        answer = frame.copy()
        answer[..., :3] = (104 + np.rint(5*np.sin(2*np.pi*(np.arange(W)+.5)/16)))[None, :, None]
        frame.tofile(tmp / 'giris-000.rgba')
        answer.tofile(tmp / 'nr-000.rgba')

        def texture(exe, mode):
            subprocess.run([exe, tmp, str(W), str(H), '1', '1', '1', '0', '0', str(mode)],
                           cwd=tmp, check=True, stdout=subprocess.DEVNULL, timeout=120)
            return np.fromfile(tmp / 'cikis-000.f16', '<f2').reshape(H, W, 4)
        fixed = texture(after, 0)
        assert np.array_equal(texture(before, 0), fixed)
        norm = answer[32:-32, 32:-32, 0].std()
        signal = lambda v: float(v[32:-32, 32:-32, 0].astype(float).std()*255/norm)
        fine, normal = signal(texture(before, 1)), signal(fixed)
        print('TEXTURE219 retained 8x8 vs 16x16', fine, normal, flush=True)
        assert normal > .95 and fine < normal*.9


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
