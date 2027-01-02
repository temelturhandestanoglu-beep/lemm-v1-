"""D3D12 WARP. One guard, 160 frames, every setting drawn anew: the halo rule, HUD guard, temporal smoothing, dither, tone and
colour match, both legacy strengths, a changing active size, pauses, resets and guard-off gaps.

  python tests/lemmylevni2/edge_fuzz217.py <GoruntuKoruma.h of e1430906>   (Windows, MSVC environment)

The earlier guard with today's rule in the place of its own (halo_rule223.py) gives the same bits in every frame. With the option on
only pixels at an outline differ from the same run without it, none is brighter, none sinks below its surroundings, and no value is
invalid."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from edge_line217 import LUMA
from edge_mix217 import build
from halo211 import warp
from halo_rule223 import with_rule

W, H, FRAMES = 208, 144, 160


def harness():
    src = (warp.ROOT / 'tests/goruntu_koruma_warp.cpp').read_text(encoding='utf-8-sig')
    for old, new in [
            ('            const UINT phase = i % 8;\n            UINT activeW = w, activeH = h;\n',
             '            const UINT phase = 0;\n            UINT activeW = w, activeH = h;\n            {\n'
             '                static std::ifstream plan(dir + "/plan.txt");\n'
             '                int dither, temporal, halo, act, again;\n                float strength;\n'
             '                if (!(plan >> s.tone >> s.colour >> s.hud >> dither >> temporal >> halo >> strength >>\n'
             '                      activeW >> activeH >> act >> again))\n                    return 45;\n'
             '                s.dither = dither != 0;\n                s.temporal = temporal != 0;\n                s.halo = halo != 0;\n'
             '                cut = again != 0;\n                if (!match(s, strength, false))\n'
             '                    return 46;\n                if (act == 1)\n                    guard.Idle();\n'
             '                if (act == 2)\n                    guard.Invalidate();\n                if (act == 3)\n                {\n'
             '                    const AmdPreSr::GoruntuKoruma::Settings blank {};\n'
             '                    if (guard.Record(g.cmd.Get(), frame.Get(), answer.Get(), w, h, blank, false, false) != answer.Get())\n'
             '                        return 47;\n                }\n            }\n'),
            ('                                  i == 0 || ((mode & 16) && i == 3), false);', '                                  i == 0 || cut, false);'),
            ('    ID3D12Resource* priorOutput = nullptr;\n', '    ID3D12Resource* priorOutput = nullptr;\n    bool cut = false;\n')]:
        assert src.count(old) == 1, old
        src = src.replace(old, new)
    return src


def frames():
    """Two dark figures of different softness before a lit wall, moving and stopping, a sign that stays, NR's line at every edge."""
    y, x = np.mgrid[:H, :W].astype('f')
    rng = np.random.default_rng(24121620)
    grain = rng.normal(0, .5, (H, W + 400))
    sign = (y > 8) & (y < 22) & (x > 8) & (x < 60) & ((x.astype(int) % 6 < 2) | (y.astype(int) % 8 == 3))
    cx, cy, scroll, vx, vy, out = 70., 80., 0, 0., 0., []
    for i in range(FRAMES):
        if i % 7 == 0:
            vx, vy = rng.integers(-4, 5), rng.integers(-2, 3)
            if rng.random() < .4:
                vx = vy = 0
        cx, cy = np.clip(cx + vx, 40, 100), np.clip(cy + vy, 60, 100)
        scroll = int(np.clip(scroll + vx, 0, 399))
        d = np.minimum((np.hypot(x - cx, y - cy) - 26) / .5, (np.maximum(np.abs(x - cx - 75), np.abs(y - cy - 8)) - 21) / .9)
        t = np.clip(.5 + d / 2, 0, 1)
        flash = 1.25 if i % 41 == 40 else 1.
        game = (12 + 128 * t + grain[:, scroll:scroll + W] * t) * flash
        nr = game + 34 * (1 - t) - 4 * t + 270 * t * (1 - t) + rng.integers(-1, 2, (H, W))
        game, nr = np.where(sign, 236, game), np.where(sign, 247, nr)
        pair = [np.full((H, W, 4), 90, 'u1') for _ in range(2)]
        for a, v in zip(pair, (game, nr)):
            a[..., :3] = np.rint(np.clip(v[..., None] * np.array([1.02, 1., .95]), 0, 255))
        out.append((*pair, np.minimum(np.abs(np.hypot(x - cx, y - cy) - 26),
                                      np.abs(np.maximum(np.abs(x - cx - 75), np.abs(y - cy - 8)) - 21))))
    return out


def plan():
    rng = np.random.default_rng(24121621)
    rows, size = [], (W, H)
    keep = None
    for i in range(FRAMES):
        if keep is None or rng.random() < .3:
            pick = lambda p, *v: float(rng.choice(v)) if rng.random() < p else 0.
            legacy = rng.random() < .2
            keep = [pick(.9, .3, .6) if legacy else 0., pick(.9, .3, .6) if legacy else 0., pick(.5, .3, .7, 1.), int(rng.random() < .5),
                    int(rng.random() < .5), int(rng.random() < .8)]
            rng.random()       # drew Sade's own rule until 2.1.22; drawn still, so that the plan stays the one it was
            keep.append(0. if legacy else pick(.5, .4, 1.))
            if not any(keep[:5]) and not keep[6]:
                keep[3] = 1    # something other than the halo option stays on, so that both runs have a picture
        if rng.random() < .12:
            size = (int(rng.integers(W // 2, W + 1)), int(rng.integers(H // 2, H + 1))) if rng.random() < .6 else (W, H)
        rows.append([*keep, *size, int(rng.choice([0, 0, 0, 0, 0, 0, 1, 2, 3])), int(rng.random() < .05)])
    return rows


def main(prior):
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        (tmp / 'prior.h').write_text(with_rule(prior.read_text(encoding='utf-8-sig')), encoding='utf-8')
        old, new = build(tmp, harness(), tmp / 'prior.h', 'old'), build(tmp, harness(), warp.AMD / 'GoruntuKoruma.h', 'new')
        seq, rows = frames(), plan()
        for i, (game, nr, _) in enumerate(seq):
            game.tofile(tmp / f'giris-{i:03d}.rgba')
            nr.tofile(tmp / f'nr-{i:03d}.rgba')

        def run(exe, halo):
            """halo: on or off for the whole run, or None: as drawn for each frame."""
            text = [' '.join(str(v) for v in [*r[:5], r[5] if halo is None else halo, *r[6:]]) for r in rows]
            (tmp / 'plan.txt').write_text('\n'.join(text) + '\n', encoding='ascii')
            for i in range(FRAMES):
                (tmp / f'cikis-{i:03d}.f16').unlink(missing_ok=True)
            subprocess.run([exe, tmp, str(W), str(H), str(FRAMES), '0', '0', '0', '0', '0'], cwd=tmp, check=True, timeout=600,
                           stdout=subprocess.DEVNULL)
            return np.stack([np.fromfile(tmp / f'cikis-{i:03d}.f16', '<u2').reshape(H, W, 4) for i in range(FRAMES)])

        seen = {halo: run(new, halo) for halo in (0, 1, None)}
        for halo, out in seen.items():
            np.testing.assert_array_equal(run(old, halo), out, err_msg=f'halo {halo}')
        # None: switched on and off at any frame.
        live = np.zeros((FRAMES, H, W), bool)
        for i, r in enumerate(rows):
            live[i, :r[8], :r[7]] = True
        assert np.isfinite(seen[None].view('<f2')[live]).all(), 'invalid value'
        off, on = seen[0], seen[1]
        changed, worst = 0, 0.
        history = np.zeros((H, W), bool)
        for i, (_, _, d) in enumerate(seq):
            a, b = off[i].view('<f2').astype('f'), on[i].view('<f2').astype('f')
            assert np.isfinite(b[live[i]]).all(), (i, 'invalid value')
            band = d < 7
            history |= band           # temporal smoothing may carry an earlier outline's pixels
            # The sign is HUD text with steps of its own: judged apart, with the letters' own small limit.
            y, x = np.mgrid[:H, :W]
            sign = (y < 30) & (x < 68)
            away = live[i] & ~history & ~sign
            # Exact, but for the match alone: without another option there is no last pass (edge_mix217.py), one half-float step.
            np.testing.assert_allclose(on[i][away].astype('i4'), off[i][away].astype('i4'), rtol=0, atol=int(not any(rows[i][:5])),
                                       err_msg=f'{i}: changed away from every outline')
            p, q = a[..., :3] @ LUMA * 255, b[..., :3] @ LUMA * 255
            letters = live[i] & ~history & sign
            assert np.abs(q - p)[letters].max(initial=0) <= (4.6 if rows[i][4] else 2.5), (i, 'letters', np.abs(q - p)[letters].max())
            near = live[i] & band
            assert (q <= p + (4.6 if rows[i][4] else 1.01))[near].all(), (i, 'brighter', (q - p)[near].max())
            least = np.minimum.reduce([np.roll(p, (j, k), (0, 1)) for j in range(-2, 3) for k in range(-2, 3)])
            inner = np.zeros((H, W), bool)
            inner[3:rows[i][8] - 3, 3:rows[i][7] - 3] = True
            worst = max(worst, float((least - q)[inner & band].max()))
            changed += int((np.abs(p - q)[live[i]] > 2).sum())
        print(f'edge_fuzz217: {changed} pixels changed by more than 2 codes in {FRAMES} frames, darkest below surroundings '
              f'{worst:.2f} codes', flush=True)
        assert changed > 5000 and worst <= 5.
        print(f'PASS edge_fuzz217: {FRAMES} frames of random settings, sizes, pauses and resets; everything but the rule bit-identical '
              'to the earlier guard', flush=True)


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
