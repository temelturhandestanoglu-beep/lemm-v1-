"""Reproduces the tables in README.md.  Usage: python3 -I karsilastir.py <extracted Lemmylevni-Kareler folder>"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim
from sahneler import scenes

# NR answers: the World at War calibration (sim.nr_model defaults) and a Call of Duty 2-like one
# (18 Dec log: shadows lifted, mid tones and highlights darker, chroma -14%)
COD2 = dict(toe=-4.0, toe_width=32.0, hi_mean=-15.0, hi_spread=8.0, mid=-8.0, sat=0.85, hue_deg=6.0)
LM = sim.level_match
v4 = lambda f, a: LM(f, a, box=1, flat=(.02, .06))
v7 = lambda f, a: LM(f, a, box=1, flat=(.02, .06), presmooth=5)
METHODS = {
    '2.1.15 koruma': lambda f, a: sim.guard215(f, a, dither=False),
    'Seviye eşleme V4': v4,
    'Seviye eşleme V7': v7,
    'V7 + 2.1.15 koruma': lambda f, a: sim.guard215(f, v7(f, a), dither=False),
}
CASES = [('WaW-NR', {}, 'waw-fog24'), ('WaW-NR', {}, 'waw-outdoor-sky'), ('WaW-NR', {}, 'waw-indoor'),
         ('CoD2-NR', COD2, 'waw-fog24'), ('CoD2-NR', COD2, 'cod2-grey-sky'), ('CoD2-NR', COD2, 'cod2-grey-indoor')]


def row(tag, i, o, extra=''):
    return (f"| {tag} | {o['p01'] - i['p01']:+d} | {o['dark'] - i['dark']:+.2f} | {o['mid'] - i['mid']:+.2f} | "
            f"{o['bright'] - i['bright']:+.2f} | {100 * (o['C'] / i['C'] - 1):+.1f}% | {o['dE']:.4f} | {extra} |")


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
