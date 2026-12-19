"""2.1.16 tone and colour match: the 1440p tables and the camera-pan tables of README.md (section 2.1.16).

    python3 -I degerlendir216.py <extracted Lemmylevni-Kareler folder>   (numpy, scipy, Pillow; ~25 min on 2 cores)

Scenes: the 11 Dec World at War frame (2560x1440, game footage, not in the repository) as in sahneler.py, at full size.
NR answers: sim.nr_model (World at War calibration) and the Call of Duty 2-like one of karsilastir.py.
Methods: 2.1.15's adaptive black + highlights (sim.guard215 without halo/dither), the old tone and colour fidelity
(sim.fidelity, 1/1), and the shader's tone and colour match (gpu_ref.py) at 100 % and 50 %.
Pan: the frame moved 3 px right and 1 px down per frame; the change of each method's correction between consecutive
frames, measured where the content went (codes, max over RGB), without NR's screen-fixed fields.
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim  # noqa: E402
import gpu_ref  # noqa: E402

COD2 = dict(toe=-4.0, toe_width=32.0, hi_mean=-15.0, hi_spread=8.0, mid=-8.0, sat=0.85, hue_deg=6.0)


def sky(h, w, seed=3):
    rng = np.random.default_rng(seed)
    yy = np.linspace(0, 1, h)[:, None]
    cloud = gaussian_filter(rng.standard_normal((h, w)), 36)
    cloud /= cloud.std()
    v = np.clip(245 - 70 * yy + 12 * cloud, 0, 255) / 255
    return np.clip(np.stack([v * .93, v * .97, v * 1.0], -1), 0, 1).astype(np.float32)


def grey(x, keep=.35, tint=(.006, .012)):
    L = sim.lab(sim.s2l(x))
    L[..., 1] = L[..., 1] * keep + tint[0]
    L[..., 2] = L[..., 2] * keep + tint[1]
    return sim.l2s(np.clip(sim.unlab(L), 0, 1)).astype(np.float32)


def scenes(folder):
    mid = np.asarray(Image.open(os.path.join(folder, '20261211-023713-derinlik/renk-000.png')).convert('RGB'),
                     np.float32) / 255
    h, w = mid.shape[:2]
    fog = gaussian_filter(mid, (8, 8, 0))
    fog = (23 / 255 + 0.30 * fog + 0.15 * (mid - fog)).astype(np.float32)
    out = (24 / 255 + 0.8 * mid).astype(np.float32)
    m = np.zeros((h, w, 1), np.float32)
    m[:600] = 1
    m = gaussian_filter(m, (12, 12, 0))
    outdoor = (m * sky(h, w) + (1 - m) * out).astype(np.float32)
    return {'waw-indoor': mid, 'waw-fog24': fog, 'waw-outdoor-sky': outdoor,
            'cod2-grey-indoor': grey(mid), 'cod2-grey-sky': grey(outdoor)}


METHODS = {
    '2.1.15 siyah + parlak': lambda f, a: sim.guard215(f, a, halo=False, dither=False),
    'Eski ton + renk sadakati (1/1)': lambda f, a: sim.fidelity(f, a, 1.0, 1.0),
    'Ton ve renk eşleme %100': lambda f, a: gpu_ref.level_match_gpu(f, a, 1.0),
    'Ton ve renk eşleme %50': lambda f, a: gpu_ref.level_match_gpu(f, a, .5),
}
CASES = [('WaW-NR', {}, 'waw-fog24'), ('WaW-NR', {}, 'waw-outdoor-sky'), ('WaW-NR', {}, 'waw-indoor'),
         ('CoD2-NR', COD2, 'waw-fog24'), ('CoD2-NR', COD2, 'cod2-grey-sky'), ('CoD2-NR', COD2, 'cod2-grey-indoor')]


def row(tag, i, o, extra=''):
    return (f"| {tag} | {o['p01'] - i['p01']:+d} | {o['dark'] - i['dark']:+.2f} | {o['mid'] - i['mid']:+.2f} | "
            f"{o['bright'] - i['bright']:+.2f} | {100 * (o['C'] / i['C'] - 1):+.1f}% | {o['dE']:.4f} | {extra} |")


def pan(S, name, kw, frames=5, step=(1, 3), size=(1296, 2304)):
    H, W = size
    big = S[name]
    kw = dict(kw, region=0.0, hi_spread=0.0)
    pairs = []
    for t in range(frames):
        oy, ox = 40 + step[0] * t, 60 + step[1] * t
        src = (np.rint(big[oy:oy + H, ox:ox + W] * 255) / 255).astype(np.float32)
        pairs.append((src, (np.rint(sim.nr_model(src, seed=0, **kw) * 255) / 255).astype(np.float32)))
    outs = {
        'Eski ton + renk sadakati (1/1)': [sim.fidelity(f, a, 1.0, 1.0) for f, a in pairs],
        'Eşleme, yumuşatmasız (prior 2)': [],
        'Ton ve renk eşleme (2.1.16)': gpu_ref.level_match_sequence(pairs, 1.0),
    }
    old = gpu_ref.PRIOR
    gpu_ref.PRIOR = 2.0
    outs['Eşleme, yumuşatmasız (prior 2)'] = [gpu_ref.apply(f, a, gpu_ref.grid(f, a)) for f, a in pairs]
    gpu_ref.PRIOR = old
    for tag, out in outs.items():
        stats = []
        for t in range(1, frames):
            c, p = out[t] - pairs[t][1], out[t - 1] - pairs[t - 1][1]
            d = np.abs(c[64:-64, 64:-64] - p[64 + step[0]:H - 64 + step[0], 64 + step[1]:W - 64 + step[1]]).max(-1) * 255
            stats.append((d.mean(), np.percentile(d, 99), np.percentile(d, 99.9), d.max()))
        r = np.array(stats)
        print(f'| {name} | {tag} | {r[:, 0].mean():.3f} | {r[:, 1].mean():.3f} | {r[:, 2].mean():.3f} | '
              f'{r[:, 3].max():.2f} |', flush=True)


if __name__ == '__main__':
    S = scenes(sys.argv[1])
    for nrname, kw, name in CASES:
        src = S[name]
        i, _ = sim.meter(src, src)
        nr = sim.nr_model(src, seed=0, **kw)
        _, n = sim.meter(src, nr)
        print(f"\n{nrname} / {name}\n\n| Yöntem | p0.1 | Gölge | Orta | Parlak | Doygunluk | dE | NR ayrıntısı |\n"
              "|---|---:|---:|---:|---:|---:|---:|---:|")
        print(row('Ham NR', i, n, '1.000'))
        for tag, m in METHODS.items():
            _, o = sim.meter(src, m(src, nr))
            print(row(tag, i, o, f"{sim.detail_kept2(src, m, **kw):.3f}"), flush=True)
    print('\n| Sahne | Yöntem | Ortalama | p99 | p99,9 | En büyük |\n|---|---|---:|---:|---:|---:|')
    for name, kw in [('waw-indoor', {}), ('waw-outdoor-sky', {}), ('cod2-grey-sky', COD2)]:
        pan(S, name, kw)
