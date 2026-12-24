"""D3D12 WARP. Sade's own rule for the bright line along a silhouette (EdgeLine in GoruntuKoruma.h), with the shipped bytecode.

The scene is what the real network showed on 24 December: NR lifts a dark figure, darkens the lit wall a little, and the pixels
that smooth the edge between them (2.00 and above) come out brighter than both. No game and no NR weights are involved."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

LUMA = np.array([.2126, .7152, .0722], 'f')
SADE = 262144
NEAR = [(3, 0), (2, 2), (0, 3), (-2, 2), (-3, 0), (-2, -2), (0, -3), (2, -2)]
FAR = [(7, 0), (5, 5), (0, 7), (-5, 5), (-7, 0), (-5, -5), (0, -7), (5, -5)]


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def reference(frame, answer, hdr):
    """The rule in numpy: 0..1 display values or linear light, (h, w, 3) float."""
    h, w = frame.shape[:2]
    y, z = frame @ LUMA, answer @ LUMA
    yy, xx = np.mgrid[:h, :w]
    at = lambda a, o: a[np.clip(yy + o[1], 0, h - 1), np.clip(xx + o[0], 0, w - 1)]
    near = np.stack([at(y, o) for o in NEAR])
    first = np.concatenate([near[::2], y[None]])
    lo, hi = first.min(0), first.max(0)
    on = hi - lo > (.14 * hi if hdr else 13 / 255)
    lo, hi = np.minimum(lo, near.min(0)), np.maximum(hi, near.max(0))
    scale = 1 / np.maximum(hi, 1e-6)
    code = (lambda v: .75 * np.maximum(v * scale, 0) ** (1 / 2.2)) if hdr else (lambda v: v)
    y0, z0, lo, hi = code(y), code(z), code(lo), code(hi)
    gap = hi - lo
    turns = lambda s: np.abs(s - np.roll(s, -1, 0)).sum(0)
    side = lambda v: step(.25, .75, (v - lo) / np.maximum(gap, 1e-6))
    tn = turns(side(np.stack([code(v) for v in near])))
    on &= (gap > 20 / 255) & (tn < 3)
    a = np.stack([code(at(y, o)) for o in FAR])
    c = np.stack([code(at(z, o)) for o in FAR])
    s = side(a)
    b = step(.78, .92, (a - lo) / np.maximum(gap, 1e-6))
    weight = b.sum(0) + 1e-6
    gb, zb = (b * a).sum(0) / weight, (b * c).sum(0) / weight
    whole = (1 - step(2.25, 3, tn)) * (1 - step(2.4, 3.4, turns(s))) * step(20 / 255, 32 / 255, gap) * step(.5, 1.5, weight)
    over = whole * np.maximum(0, z0 - zb - np.maximum(0, y0 - gb) - 2 / 255)
    around = {(i, j): code(at(z, (i, j))) for j in range(-2, 3) for i in range(-2, 3)}
    least = np.maximum.reduce([np.minimum.reduce([around[i + m, j + n] for m in range(3) for n in range(3)])
                               for i in (-2, -1, 0) for j in (-2, -1, 0)])
    on &= over > 0
    keep = np.clip(np.maximum(z0 - over, least) / np.maximum(z0, 1e-5), 0, 1)
    return np.where(on[..., None], answer * (keep ** 2.2 if hdr else keep)[..., None], answer)


def scenes(w=256, h=160):
    """(name, game, NR) in display values 0..1."""
    y, x = np.mgrid[:h, :w].astype('f')
    rng = np.random.default_rng(2417)
    out = []
    for i, (wall, figure, soft) in enumerate(((122, 8, .5), (176, 22, .8), (96, 30, .5), (62, 4, 1.1))):
        d = np.hypot((x - 128.3) * (1 + .08 * i), y - 84.6 + i) - 50     # signed distance to the outline
        t = np.clip(.5 + d / (2 * soft), 0, 1)                            # the share of the wall in a pixel
        grain = rng.normal(0, .5, (h, w))
        game = figure + (wall - figure) * t + grain * t
        lift = 38 * (1 - t) * (1 + .5 * np.exp(np.minimum(d, 0) / 3)) - 4 * t
        nr = game + lift + 4 * ((wall - figure) / 2 + 5) * t * (1 - t)       # half-way up it passes the wall
        out.append((f'outline {i}', game, nr))
        # The same with a small light the game itself has on the edge.
        lamp = (np.abs(d) < 1.2) & (np.abs(x - 128) < 5) & (y < 84)
        out.append((f'light {i}', np.where(lamp, wall + 60, game), np.where(lamp, wall + 66, nr)))
    # The bright side is two materials the game shows equally bright and NR does not: the brighter one's edge must not be cut down.
    d = 84.6 - y + .06 * (x - 128)
    t = np.clip(.5 + d / 1.2, 0, 1)
    one = np.clip(.5 + (x - 128.3 + .3 * d) / 1.2, 0, 1)
    game = 20 + 100 * t + rng.normal(0, .5, (h, w)) * t
    out.append(('materials', game, game + 16 * (1 - t) + (46 * one + 6 * (1 - one)) * t + 30 * t * (1 - t)))
    # Texture, stripes and one-pixel strokes: NR sharpens them, no outline is there.
    leaf = np.repeat(np.repeat(rng.integers(20, 190, (h // 2, w // 2)), 2, 0), 2, 1).astype('f')
    out.append(('texture', leaf, np.clip(leaf * 1.22 - 14, 0, 250)))
    bars = np.where(x.astype(int) % 6 < 3, 40., 150.)
    out.append(('stripes', bars, np.clip(bars * 1.25 - 12, 0, 250)))
    text = np.where(((x.astype(int) % 9 == 4) | (y.astype(int) % 13 == 6)) & (x > 40) & (x < 210), 225., 34.)
    out.append(('strokes', text, np.where(text > 100, 250, text + 9)))
    tint = np.array([1.02, 1., .95], 'f')
    return [(n, (np.clip(a[..., None] * tint, 0, 255) / 255).astype('f'), (np.clip(b[..., None] * tint, 0, 255) / 255).astype('f'))
            for n, a, b in out]


def over_both(game, nr, out, name):
    """How far (codes) a pixel of the outline stands above what NR leaves on both sides of it, beyond the game's own."""
    h, w = game.shape[:2]
    i = int(name[-1])
    y, x = np.mgrid[:h, :w].astype('f')
    d = np.hypot((x - 128.3) * (1 + .08 * i), y - 84.6 + i) - 50
    wall = (d > 4) & (d < 9)
    band = np.abs(d) < 2.5
    top, own = np.median((nr @ LUMA)[wall]), np.median((game @ LUMA)[wall])
    return 255 * np.maximum(0, (out @ LUMA) - top - np.maximum(0, (game @ LUMA) - own))[band], d


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from halo211 import SURFACE8, ref, warp

    def harness():
        src = ref.harness().replace('const bool surface = mode == 64', 'const bool surface = mode == 256 || mode == 64')
        for old, new, n in [
                ('const int mode = argc > 9 ? std::atoi(argv[9]) : 0;',
                 'const int asked = argc > 9 ? std::atoi(argv[9]) : 0;\n    const bool sade = (asked & 262144) != 0;\n'
                 '    const int mode = asked & 262143;', 1),
                ('own(s, (mode & 262144) != 0)', 'own(s, sade)', 1),
                ('answer.Get(), 3u)', 'answer.Get(), 3u, sade)', 1), ('answer.Get(), 0u)', 'answer.Get(), 0u, sade)', 3)]:
            assert src.count(old) == n, (old, src.count(old))
            src = src.replace(old, new)
        return src

    def run(tmp, exe, mode, sade):
        hdr = mode in (ref.FP16, ref.R11)
        pairs = []
        for i, (name, game, nr) in enumerate(scenes()):
            made = []
            for img in (game, nr):
                a = np.ones((*img.shape[:2], 4), '<f2' if hdr else 'u1')
                a[..., :3] = 3 * img ** 2.2 if hdr else np.rint(img * 255)
                if mode == ref.R11:  # exactly representable values only
                    u = a[..., :3].view('<u2')
                    u &= np.array([0xfff0, 0xfff0, 0xffe0], '<u2')
                elif not hdr:
                    a[..., 3] = np.arange(img.shape[1]) % 251
                made.append(a)
            ref.pixels(made[0], mode).tofile(tmp / f'giris-{i:03d}.rgba')
            ref.pixels(made[1], mode).tofile(tmp / f'nr-{i:03d}.rgba')
            (tmp / f'cikis-{i:03d}.f16').unlink(missing_ok=True)
            pairs.append((name, *made))
        h, w = pairs[0][1].shape[:2]
        subprocess.run([exe, tmp, str(w), str(h), str(len(pairs)), '0', '0', '0', '0', str(mode | (SADE if sade else 0))],
                       cwd=tmp, check=True, timeout=240)
        back = (lambda a: (np.maximum(a.astype('f'), 0) / 3) ** (1 / 2.2)) if hdr else (lambda a: a.astype('f') / 255)
        result = []
        for i, (name, game, nr) in enumerate(pairs):
            out = np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(h, w, 4).astype('f')
            np.testing.assert_allclose(out[..., 3], nr[..., 3].astype('f') / (1 if hdr else 255), atol=1e-3)
            raw = (game[..., :3].astype('f'), nr[..., :3].astype('f')) if hdr else (back(game[..., :3]), back(nr[..., :3]))
            seen = back(out[..., :3]) if hdr else out[..., :3]
            result.append((name, raw, out[..., :3], back(game[..., :3]), back(nr[..., :3]), seen))
        return result, hdr

    def check(tmp, exe, mode):
        # Three columns at the right are outside of the surface modes' picture.
        left = np.s_[:, :-12]
        for (name, raw, out, game, nr, seen), (_, _, _, _, _, before) in zip(*[run(tmp, exe, mode, s)[0] for s in (True, False)]):
            hdr = mode in (ref.FP16, ref.R11)
            want = reference(*raw, hdr)
            np.testing.assert_allclose(out[left], want[left], atol=(.006 if hdr else .6 / 255), rtol=.012 if hdr else 0, err_msg=name)
            assert (seen <= nr + 1.01 / 255).all(), (mode, name, 'brighter than NR')
            if name.split()[0] in ('outline', 'light'):
                new, d = over_both(game, nr, seen, name)
                old, _ = over_both(game, nr, before, name)
                far = np.abs(d) > 9
                np.testing.assert_allclose(seen[far], nr[far], atol=1.01 / 255)
                dark = np.minimum.reduce([np.roll(nr @ LUMA, (j, i), (0, 1)) for j in range(-2, 3) for i in range(-2, 3)])
                assert ((seen @ LUMA)[4:-4, 4:-12] >= dark[4:-4, 4:-12] - 3 / 255).all(), (mode, name, 'a new dark line')
                print(f'{mode} {name}: above both sides, 99% {np.percentile(new, 99):.1f} codes, with the older filter '
                      f'{np.percentile(old, 99):.1f}', flush=True)
                if name.startswith('light'):   # the game's own light on the edge is not the line: it keeps NR's
                    own = (game @ LUMA) > np.median((game @ LUMA)[(d > 4) & (d < 9)]) + 40 / 255
                    assert own.any() and ((seen @ LUMA)[own] > .93 * (nr @ LUMA)[own]).all(), (mode, name)
                    continue
                assert np.percentile(new, 99) <= 7, (mode, name)
                assert np.percentile(old, 99) >= 30, (mode, name, 'the older filter already removes it: the scene shows nothing')
            elif name == 'materials':
                inside = np.zeros(nr.shape[:2], bool)
                inside[4:-4, 4:-12] = True
                least = np.minimum.reduce([np.roll(nr @ LUMA, (j, i), (0, 1)) for j in range(-2, 3) for i in range(-2, 3)])
                assert ((seen @ LUMA) >= least - 1.5 / 255)[inside].all(), (mode, 'darker than all around it')
                bright = inside & (np.mgrid[:nr.shape[0], :nr.shape[1]][1] > 130) & ((game @ LUMA) > .97 * np.median((game @ LUMA)[:60]))
                assert ((nr - seen).max(-1)[bright] <= 7 / 255).all(), (mode, 'the brighter material was cut down', (nr - seen).max(-1)[bright].max() * 255)
            else:
                changed = 100 * (np.abs(seen - nr)[left].max(-1) > 2 / 255).mean()
                print(f'{mode} {name}: {changed:.2f}% of the pixels changed', flush=True)
                assert changed <= (1. if name == 'texture' else 0.), (mode, name, changed)
        print('PASS edge_line217', mode, flush=True)

    def check_special(tmp, exe):
        # Infinite, invalid, negative and huge light, in the game's picture and in NR's: a valid pixel stays valid, an
        # infinite one stays infinite (scaled to zero it would reach the upscaler as an invalid pixel).
        rng = np.random.default_rng(1600)
        made = []
        for name, game, nr in scenes()[:8]:
            d = np.abs(over_both(game, nr, nr, name)[1])
            pair = []
            for img in (game, nr):
                a = np.ones((*img.shape[:2], 4), '<f2')
                a[..., :3] = 3 * img ** 2.2
                at = (d < 9) & (rng.random(d.shape) < .04)
                a[at, :3] = rng.choice([np.inf, -np.inf, np.nan, -.01, -5, 65504, 0], (at.sum(), 1))
                one = (d < 9) & (rng.random(d.shape) < .02)
                a[one, rng.integers(3)] = np.inf
                pair.append(a)
            made.append(pair)
        for i, (game, nr) in enumerate(made):
            game.tofile(tmp / f'giris-{i:03d}.rgba')
            nr.tofile(tmp / f'nr-{i:03d}.rgba')
            (tmp / f'cikis-{i:03d}.f16').unlink(missing_ok=True)
        h, w = nr.shape[:2]
        subprocess.run([exe, tmp, str(w), str(h), str(len(made)), '0', '0', '0', '0', str(ref.FP16 | SADE)],
                       cwd=tmp, check=True, timeout=240)
        bad = 0
        for i, (_, nr) in enumerate(made):
            out = np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(h, w, 4)
            valid = np.isfinite(nr[..., :3]).all(-1)
            assert np.isfinite(out[valid]).all(), (i, 'a valid pixel became invalid')
            np.testing.assert_array_equal(out[~valid], nr[~valid])
            y, z = (np.nan_to_num(v[..., :3].astype('f')) @ LUMA for v in (nr, out))
            assert (z <= np.maximum(y, 0) * 1.002 + 1e-5)[valid & (y >= 0)].all(), (i, 'brighter than NR')
            bad += int((~valid).sum())
        print(f'PASS edge_line217 special values: {bad} infinite or invalid pixels kept, none made', flush=True)

    with TemporaryDirectory() as folder:
        temp = Path(folder)
        subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                        warp.ROOT / 'tools/gen_nr_guard.ps1', '-OutputDirectory', temp], check=True, timeout=90)
        (temp / 'tests').mkdir()
        (temp / 'tests/goruntu_koruma_warp.cpp').write_text(harness(), encoding='utf-8')
        with patch.object(warp, 'ROOT', temp):
            runner = warp.compile_test(temp, False)
        for flag in (ref.SDR, SURFACE8, ref.FP16, ref.R11):
            check(temp, runner, flag)
        check_special(temp, runner)
