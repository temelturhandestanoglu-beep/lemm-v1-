"""D3D12 WARP. The halo rule (EdgeLine in GoruntuKoruma.h) with the shipped bytecode, against the same rule in numpy.

The scenes repeat what the real Silver network does to a dark figure before a lit wall (evidence/2.1.23/HALE.md): a neutral line about
four pixels deep inside the figure, a thinner one on the wall, a plain edit deeper in both. No game and no NR weights are involved."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

LUMA = np.array([.2126, .7152, .0722], 'f')
RING = [(5, 0), (4, 4), (0, 5), (-4, 4), (-5, 0), (-4, -4), (0, -5), (4, -4)]


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def above(y, z, game_b, game_d, nr_b, nr_d):
    """How far a pixel stands above what the two surfaces' own edits make of its game level."""
    c = 8 / 255
    allow = nr_d + np.clip((y - game_d) / np.maximum(game_b - game_d, 1e-6), 0, 1) * (nr_b - nr_d)
    allow = np.where(y < game_d, np.maximum(nr_d - (game_d - y) * np.minimum(1, (nr_d + c) / (game_d + c)), np.minimum(y, nr_d)),
                     np.where(y > game_b, (y + c) * (nr_b + c) / (game_b + c) - c, allow))
    return np.maximum(0, z - allow)


def reference(frame, answer, hdr):
    """The rule in numpy, float32 as the shader: 0..1 display values or linear light, (h, w, 3)."""
    h, w = frame.shape[:2]
    y, z = (frame @ LUMA).astype('f'), (answer @ LUMA).astype('f')
    yy, xx = np.mgrid[:h, :w]
    at = lambda a, dx, dy: a[np.clip(yy + dy, 0, h - 1), np.clip(xx + dx, 0, w - 1)]
    ring = np.stack([at(y, *o) for o in RING])
    first = np.concatenate([ring[::2], y[None]])
    on = first.max(0) - first.min(0) > (.14 * first.max(0) if hdr else 13 / 255)
    lo, hi = np.minimum(ring.min(0), y), np.maximum(ring.max(0), y)
    scale = 1 / np.maximum(hi, 1e-6)
    code = (lambda v: .75 * np.maximum(v * scale, 0) ** (1 / 2.2)) if hdr else (lambda v: v)
    y0, z0, lo, hi = code(y), code(z), code(lo), code(hi)
    gap = hi - lo
    ring = np.stack([code(v) for v in ring])
    s = step(.25, .75, (ring - lo) / np.maximum(gap, 1e-6))
    arcs = np.abs(s - np.roll(s, -1, 0)).sum(0)
    on &= (gap > 13 / 255) & (arcs < 3)
    way = np.array([np.array(o) / np.hypot(*o) for o in RING], 'f').round(5)
    nx, ny = (np.tensordot(way[:, i], ring - lo, 1).astype('f') for i in (0, 1))
    size = np.maximum(np.sqrt(nx * nx + ny * ny), 1e-6)
    nx, ny = nx / size, ny / size
    flat_b, flat_d = (s * ring).sum(0) / (s.sum(0) + 1e-4), ((1 - s) * ring).sum(0) / ((1 - s).sum(0) + 1e-4)
    flat = flat_b - flat_d
    on &= flat > 16 / 255
    there = lambda a, out, along: code(at(a, np.rint(nx * out - ny * along).astype(int), np.rint(ny * out + nx * along).astype(int)))
    colour = lambda a, out, along: np.stack([there(a[..., i], out, along) for i in range(3)], -1)
    sides = []
    for sign, level in ((1, flat_b), (-1, flat_d)):
        game, nr, weight, own, paint = [], [], [], [], []
        for far in (7, 9):
            for along in (-2, 2):
                game.append(there(y, sign * far, along))
                nr.append(there(z, sign * far, along))
                weight.append(1 - step(.15, .7, np.abs(game[-1] - level) / np.maximum(flat, 1e-6)))
                own.append(colour(frame, sign * far, along) * weight[-1][..., None])
                paint.append(colour(answer, sign * far, along) * weight[-1][..., None])
        game, nr, weight = np.stack(game), np.stack(nr), np.stack(weight)
        total = weight.sum(0) + 1e-4
        kept = weight > .5
        spread = np.where(kept, nr, 0).max(0) - np.where(kept, nr, 1e9).min(0)
        sides.append(((weight * game).sum(0) / total, (weight * nr).sum(0) / total, total, spread,
                      sum(own) / total[..., None], sum(paint) / total[..., None]))
    (game_b, nr_b, count_b, spread_b, colour_b, paint_b), (game_d, nr_d, count_d, spread_d, colour_d, paint_d) = sides
    rise, count = game_b - game_d, np.minimum(count_b, count_d)
    on &= (rise > 20 / 255) & (count > .5)
    safe = np.maximum(rise, 1e-6)
    whole = (1 - step(2.25, 3, arcs)) * step(20 / 255, 36 / 255, rise) * step(.5, 2.5, count) * \
        (1 - step(.35, .7, np.maximum(spread_b, spread_d) / safe)) * step(.25, .5, (nr_b - nr_d) / safe)
    surfaces = game_b, game_d, nr_b, nr_d
    most = above(y0, z0, *surfaces)
    along = np.max([above(there(y, out, far), there(z, out, far), *surfaces) for far in (-6, -4, 4, 6) for out in range(-3, 4)], 0)
    thin = np.zeros_like(y0)
    for far in (1, 2):
        dx, dy = np.rint(nx * far).astype(int), np.rint(ny * far).astype(int)
        u, v = code(at(y, dx, dy)), code(at(y, -dx, -dy))
        thin = np.maximum(thin, np.maximum(y0 - np.maximum(u, v), np.minimum(u, v) - y0))
    whole = whole * (1 - step(.08, .2, thin / np.maximum(rise, 60 / 255)))
    # A level between the two surfaces is judged only on the outline's own soft pixel; u and v are two pixels to either side.
    soft = (1 - step(.2, .4, (v - game_d) / safe)) * (1 - step(.2, .4, (game_b - u) / safe))
    between = np.minimum(step(.15, .35, (y0 - game_d) / safe), step(.08, .2, (game_b - y0) / safe))
    whole = whole * (1 - between * (1 - soft))
    over = np.minimum(most, 2 * along)
    over = over * whole * step(0, 4 / 255, over)
    # The surface's own colour at the light the rule allows.
    c, scales, share = 8 / 255, scale[..., None], np.clip((y0 - game_d) / safe, 0, 1)[..., None]
    code3 = (lambda v: .75 * np.maximum(v * scales, 0) ** (1 / 2.2)) if hdr else (lambda v: v)
    decode3 = lambda v: (v / .75) ** 2.2 / scales
    here, allow = code3(answer), z0 - most
    own = np.maximum((code3(frame) + c) * (paint_d + share * (paint_b - paint_d) + c) / (colour_d + share * (colour_b - colour_d) + c) - c, 0)
    light = code(decode3(own) @ LUMA) if hdr else own @ LUMA
    own = own * np.minimum(1, allow / np.maximum(light, 1e-6))[..., None] + np.maximum(0, allow - light)[..., None]
    out = np.minimum(here, here + (own - here) * (over / np.maximum(most, 1e-9))[..., None])
    # Below a quarter of an 8-bit step the pixel stays NR's, bit for bit.
    # Linear light is written to half floats, which cut the value off: nudged so that the game's level stays the game's level.
    return np.where((on & (over > 1 / 1024))[..., None], np.minimum(answer, decode3(out) * (1 + 1 / 8192)) if hdr else out, answer)


def same(got, want, label, atol, rtol=0.):
    """Equal but for a sample that falls exactly between two pixels: there two arithmetics may read a different one."""
    off = ~np.isclose(got, want, rtol=rtol, atol=atol).all(-1)
    assert off.mean() <= 5e-4, (label, 'not the reference', int(off.sum()), float(np.abs(got - want).max()))
    if off.any():
        print(f'{label}: {off.sum()} of {off.size} pixels read a neighbouring sample', flush=True)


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
        # Silver, two passes, per pixel inside 25 23 13 6 2, on the wall 5 3 1 above the plain edits of -3 and +6.
        line = np.interp(d, [-6, -5, -4, -3, -2, -.5, .5, 2, 3.5, 5], [0, 2, 6, 13, 23, 25, 6, 3, 1, 0])
        nr = game - 3 * (1 - t) + 6 * t + line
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
    # A wide light NR makes itself: it falls off over sixty pixels and is no line.
    d = np.hypot(x - 128.3, y - 84.6) - 50
    t = np.clip(.5 + d, 0, 1)
    game = 18 + 110 * t
    out.append(('glow', game, game + 40 * np.exp(-np.abs(d) / 60)))
    tint = np.array([1.02, 1., .95], 'f')
    return [(n, (np.clip(a[..., None] * tint, 0, 255) / 255).astype('f'), (np.clip(b[..., None] * tint, 0, 255) / 255).astype('f'))
            for n, a, b in out]


def added(game, nr, out, name):
    """Codes of light left beside the outline beyond the plain edit of the surface it lies on, and the distance to the outline."""
    h, w = game.shape[:2]
    i = int(name[-1])
    y, x = np.mgrid[:h, :w].astype('f')
    d = np.hypot((x - 128.3) * (1 + .08 * i), y - 84.6 + i) - 50
    edit = 255 * ((out - game) @ LUMA)
    plain = np.where(d > 0, np.median((255 * (nr - game) @ LUMA)[(d > 8) & (d < 14)]), np.median((255 * (nr - game) @ LUMA)[(d < -8) & (d > -14)]))
    return np.where(np.abs(d) < 5.5, np.maximum(0, edit - np.maximum(plain, 0)), 0), d


def limits(label, name, game, nr, seen):
    """What the rule has to do on every scene, whatever its formula."""
    change = np.abs(seen - nr).max(-1)
    assert (seen <= nr + 1.01 / 255).all(), (label, 'brighter than NR')
    if name.split()[0] in ('outline', 'light'):
        before, d = added(game, nr, nr, name)
        after, _ = added(game, nr, seen, name)
        near, inner = np.abs(d) < 5.5, np.s_[8:-8, 8:-16]
        assert (change[np.abs(d) > 11][:] <= 1.01 / 255).all(), (label, 'changed away from the outline')
        dark = np.minimum.reduce([np.roll(nr @ LUMA, (j, i), (0, 1)) for j in range(-2, 3) for i in range(-2, 3)])
        least = np.minimum(dark, np.minimum(game @ LUMA, np.median((nr @ LUMA)[d < -8])))
        assert ((seen @ LUMA)[inner] >= least[inner] - 1.5 / 255).all(), (label, 'a new dark line')
        print(f'{label}: light beside the outline {before[near].mean():.2f} -> {after[near].mean():.2f} codes, '
              f'99% {np.percentile(before[near], 99):.1f} -> {np.percentile(after[near], 99):.1f}', flush=True)
        if name.startswith('light'):  # the game's own light on the edge keeps NR's
            own = (game @ LUMA) > np.median((game @ LUMA)[(d > 4) & (d < 9)]) + 40 / 255
            assert own.any() and ((seen @ LUMA)[own] > .93 * (nr @ LUMA)[own]).all(), label
        assert after[near].mean() <= .1 * before[near].mean() and np.percentile(after[near], 99) <= 6, label
        return
    share = 100 * (change > 2.01 / 255).mean()
    print(f'{label}: {share:.2f}% of the pixels changed, at most {change.max() * 255:.1f} codes', flush=True)
    if name == 'materials':
        least = np.minimum.reduce([np.roll(nr @ LUMA, (j, i), (0, 1)) for j in range(-2, 3) for i in range(-2, 3)])
        inside = np.zeros(change.shape, bool)
        inside[4:-4, 4:-14] = True
        assert ((seen @ LUMA) >= least - 1.5 / 255)[inside].all(), (label, 'darker than all around it')
        bright = inside & (np.mgrid[:nr.shape[0], :nr.shape[1]][1] > 130) & ((game @ LUMA) > .97 * np.median((game @ LUMA)[:60]))
        assert change[bright].max() <= 12 / 255, (label, 'the brighter material was cut down', change[bright].max() * 255)
    elif name == 'glow':
        assert change.max() <= 8 / 255, (label, 'a wide light was cut down')
    else:
        assert share <= (1. if name == 'texture' else 0.), label


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from halo211 import SURFACE8, ref, warp

    def harness():
        src = ref.harness().replace('const bool surface = mode == 64', 'const bool surface = mode == 256 || mode == 64')
        assert 'const bool surface = mode == 256' in src
        return src

    def run(tmp, exe, mode):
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
        subprocess.run([exe, tmp, str(w), str(h), str(len(pairs)), '0', '0', '0', '0', str(mode)], cwd=tmp, check=True, timeout=240)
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
        left = np.s_[:, :-14]
        pictures, hdr = run(tmp, exe, mode)
        for name, raw, out, game, nr, seen in pictures:
            same(out[left], reference(*raw, hdr)[left], f'{mode} {name}', .006 if hdr else .6 / 255, .012 if hdr else 0)
            limits(f'{mode} {name}', name, game, nr, seen)
        print('PASS edge_line217', mode, flush=True)

    def check_special(tmp, exe):
        # Infinite, invalid, negative and huge light, in the game's picture and in NR's: a valid pixel stays valid, an
        # infinite one stays infinite (scaled to zero it would reach the upscaler as an invalid pixel).
        rng = np.random.default_rng(1600)
        made = []
        for name, game, nr in scenes()[:8]:
            d = np.abs(added(game, nr, nr, name)[1])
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
        subprocess.run([exe, tmp, str(w), str(h), str(len(made)), '0', '0', '0', '0', str(ref.FP16)], cwd=tmp, check=True, timeout=240)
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
