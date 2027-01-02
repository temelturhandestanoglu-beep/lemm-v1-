"""D3D12 WARP. The halo rule beside every other correction of the guard, against a frozen earlier guard.

  python tests/lemmylevni2/edge_mix217.py <GoruntuKoruma.h of e1430906>   (Windows, MSVC environment)

1. The earlier guard with today's rule in the place of its own (halo_rule223.py), the option off and on: every output bit is the same,
   with the HUD guard, temporal smoothing, dither, the tone and colour match and both legacy strengths, alone and together, on 8-bit
   frames and on pre-SR float surfaces. So nothing but the rule itself has changed.
2. The option on, together with the same corrections: only pixels at the outline change, none gets brighter, none sinks below its
   surroundings, still frames do not flicker more, the line goes."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from edge_line217 import LUMA
from halo211 import ref, warp
from halo_rule223 import with_rule

W, H, FRAMES = 256, 160, 9
TEMPORAL, HALO = 2, 8
# name: tone, colour, hud, dither, temporal, match
MIX = {'alone': (0, 0, 0, 0, 0, 0), 'hud': (0, 0, .45, 0, 0, 0), 'hud full + temporal': (0, 0, 1, 0, 1, 0),
       'dither': (0, 0, 0, 1, 0, 0), 'temporal': (0, 0, 0, 0, 1, 0), 'match': (0, 0, 0, 0, 0, 1),
       'legacy strengths': (.5, .5, 0, 0, 0, 0), 'all': (0, 0, .6, 1, 1, .75)}


def sequence(seed):
    """A dark figure before a wall; it stands, moves two pixels a frame, stands again. A fixed bright sign is the HUD."""
    wall, figure, soft = ((122, 8, .5), (176, 22, .8))[seed]
    y, x = np.mgrid[:H, :W].astype('f')
    rng = np.random.default_rng(171 + seed)
    grain = rng.normal(0, .5, (H, W + 64))
    sign = (y > 12) & (y < 30) & (x > 12) & (x < 70) & ((x.astype(int) % 7 < 2) | (y.astype(int) % 9 == 3))
    out = []
    for i in range(FRAMES):
        go = 2 * min(max(i - 2, 0), 4)
        d = np.hypot(x - 120.3 - go, y - 88.6) - 48
        t = np.clip(.5 + d / (2 * soft), 0, 1)
        game = figure + (wall - figure) * t + grain[:, go:go + W] * t
        nr = game + 38 * (1 - t) * (1 + .5 * np.exp(np.minimum(d, 0) / 3)) - 4 * t + 4 * ((wall - figure) / 2 + 5) * t * (1 - t)
        nr = nr + rng.integers(-1, 2, (H, W))
        game, nr = np.where(sign, 236, game), np.where(sign, 247, nr)
        rgba = [np.full((H, W, 4), 200, 'u1') for _ in range(2)]
        for a, v in zip(rgba, (game, nr)):
            a[..., :3] = np.rint(np.clip(v[..., None] * np.array([1.02, 1., .95]), 0, 255))
        out.append((*rgba, d))
    return out


def build(tmp, source, header, name):
    path = '../OptiScaler/dlssnr/amd/GoruntuKoruma.h'
    assert source.count(path) == 1
    (tmp / f'{name}.cpp').write_text(source.replace(path, header.as_posix()), encoding='utf-8')
    subprocess.run(['cl', '/nologo', '/std:c++20', '/O2', '/EHsc', '/MT', '/utf-8', '/DNOMINMAX', '/I' + str(warp.AMD),
                    f'{name}.cpp', '/Fe:' + str(tmp / f'{name}.exe')], cwd=tmp, check=True)
    return tmp / f'{name}.exe'


def run(tmp, exe, frames, mix, mode, size=(W, H)):
    tone, colour, hud, dither, temporal, match = mix
    for i in range(frames):
        (tmp / f'cikis-{i:03d}.f16').unlink(missing_ok=True)
    subprocess.run([exe, tmp, *map(str, size), str(frames), str(tone), str(colour), str(hud), str(dither),
                    str(mode | (TEMPORAL if temporal else 0)), str(match)], cwd=tmp, check=True, timeout=300,
                   stdout=subprocess.DEVNULL)
    return np.stack([np.fromfile(tmp / f'cikis-{i:03d}.f16', '<u2').reshape(size[1], size[0], 4) for i in range(frames)])


def light(bits):
    return bits.view('<f2')[..., :3].astype('f') @ LUMA * 255


def excess(z, game, d):
    wall = (d > 5) & (d < 10)
    own = np.maximum(0, game - np.median(game[wall]))
    return np.percentile(np.maximum(0, z - np.median(z[wall]) - own)[np.abs(d) < 2.5], 99)


def main(prior):
    source = (warp.ROOT / 'tests/goruntu_koruma_warp.cpp').read_text(encoding='utf-8-sig')
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        (tmp / 'prior.h').write_text(with_rule(prior.read_text(encoding='utf-8-sig')), encoding='utf-8')
        old, new = build(tmp, source, tmp / 'prior.h', 'old'), build(tmp, source, warp.AMD / 'GoruntuKoruma.h', 'new')
        same = 0
        for seed in range(2):
            seq = sequence(seed)
            for i, (game, nr, _) in enumerate(seq):
                game.tofile(tmp / f'giris-{i:03d}.rgba')
                nr.tofile(tmp / f'nr-{i:03d}.rgba')
            games = [g[..., :3].astype('f') @ LUMA for g, _, _ in seq]
            for name, mix in MIX.items():
                for halo in (0, HALO):
                    if not halo and not any(mix):
                        continue  # nothing is on: the guard hands NR's picture back untouched
                    a, b = run(tmp, old, FRAMES, mix, halo), run(tmp, new, FRAMES, mix, halo)
                    np.testing.assert_array_equal(a, b, err_msg=f'{name}, halo {halo}: not the earlier guard')
                    same += a.size
                    if not halo:
                        off = b
                if not any(mix):
                    off = np.ones_like(a)
                    for i, (_, nr, _) in enumerate(seq):
                        off[i] = (nr.astype('f') / 255).astype('<f2').view('<u2')
                on = b
                np.testing.assert_array_equal(on[..., 3], off[..., 3])
                worst, lines, flicker = 0., [], []
                # The sign is HUD text: its strokes have steps of their own. Judged apart, with the letters' own small limit.
                y, x = np.mgrid[:H, :W]
                sign = (y > 4) & (y < 38) & (x > 4) & (x < 78)
                # Temporal smoothing keeps a share of the last output where the game's picture stands still, and the figure's flat
                # inside does while the figure walks. There the outline of every earlier frame counts as well: what the rule took
                # off then is not handed on. (The old rule hardly touched the inside, so this never showed.)
                reach = np.minimum.accumulate([np.abs(d) for *_, d in seq]) if mix[4] else [np.abs(d) for *_, d in seq]
                for i, (_, _, d) in enumerate(seq):
                    p, q = light(off[i]), light(on[i])
                    away = (reach[i] > 7) & ~sign
                    letters = np.abs(q - p)[(np.abs(d) > 7) & sign].max()
                    assert letters <= 2.5, (name, i, 'letters', letters)
                    if any(mix[:5]):
                        np.testing.assert_array_equal(on[i][away], off[i][away], err_msg=f'{name} {i}: changed away from the outline')
                        passed = (np.abs(d) > 7) & (reach[i] <= 7) & ~sign
                        assert (q <= p + .1)[passed].all(), (name, i, 'light handed on', (q - p)[passed].max())
                    elif any(mix):
                        # The match alone writes the picture itself. With any other option the last pass follows and takes it to
                        # linear light and back: one step of a half float, 0.03 of an 8-bit code.
                        np.testing.assert_allclose(on[i][away].astype('i4'), off[i][away].astype('i4'), atol=1, rtol=0, err_msg=name)
                    else:
                        np.testing.assert_allclose(q[away], p[away], atol=.3)
                    assert (q <= p + 1.01).all(), (name, i, 'brighter', (q - p).max())
                    # Darker than all around it and than its own surface further in (NR's picture carries one code of noise).
                    least = np.minimum.reduce([np.roll(p, (j, k), (0, 1)) for j in range(-2, 3) for k in range(-2, 3)])
                    least = np.minimum(least, np.median(p[(d < -8) & (d > -14)]))
                    worst = max(worst, float((least - q)[3:-3, 3:-3].max()))
                    before, after = excess(p, games[i], d), excess(q, games[i], d)
                    if before >= 12:
                        lines.append((before, after))
                    if i in (1, 2, 7, 8):  # standing: this frame against the one before
                        band = np.abs(d) < 4
                        flicker.append([np.abs(z - light(o[i - 1]))[band].mean() for z, o in ((p, off), (q, on))])
                before, after = np.array(lines).T
                f = np.mean(flicker, 0)
                print(f'{seed} {name}: line 99% {before.mean():.1f} -> {after.mean():.1f} codes ({len(lines)} frames), '
                      f'darkest below surroundings {worst:.2f}, standing flicker {f[0]:.2f} -> {f[1]:.2f}', flush=True)
                assert len(lines) >= 4 and (after <= .4 * before).all(), (name, lines)
                assert worst <= 2.5, (name, worst)
                assert f[1] <= f[0] * 1.03 + .05, (name, f)
        # The pre-SR surface path, float textures.
        source = ref.harness().replace('#define LEMMY_GUARD_DXBC 1\n#define LEMMY_VERIFY_GUARD_DXBC 1\n', '')
        old, new = build(tmp, source, tmp / 'prior.h', 'oldf'), build(tmp, source, warp.AMD / 'GoruntuKoruma.h', 'newf')
        for mode in (ref.FP16, ref.R11):
            for i in range(3):
                for a, kind in zip(ref.pair(mode, i == 1), ('giris', 'nr')):
                    ref.pixels(a, mode).tofile(tmp / f'{kind}-{i:03d}.rgba')
            size = a.shape[1], a.shape[0]
            x, y = (run(tmp, e, 3, MIX['alone'], mode, size) for e in (old, new))
            np.testing.assert_array_equal(x, y, err_msg=f'surface {mode}')
            same += x.size
        print(f'PASS edge_mix217: {same} output values equal to the earlier guard with the same rule; the rule with {len(MIX)} settings',
              flush=True)


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
