#!/usr/bin/env python3
"""koruma_ref'i gerçek bir oyun karesinde (World at War) yapay NR kaymasıyla sınar.
Yapay NR: siyah kaldırma, doygunluk artışı, sıcak ton kayması ve ayrıntı vurgusu (yerel kontrast)."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
sys.path.insert(0, str(Path(__file__).resolve().parent))
import koruma_ref as k


def bulanik(x, r=8):
    from scipy.ndimage import gaussian_filter
    return gaussian_filter(x, (r, r, 0)[:x.ndim], mode='nearest')


def ayrinti(x, r=2):
    return x - bulanik(x, r)


def olc(ad, orig, img, nr):
    lo, li = k.lab(k.s2l(orig)), k.lab(k.s2l(img))
    bo, bi = bulanik(lo, 8), bulanik(li, 8)
    de = np.linalg.norm(bo - bi, axis=-1)
    karanlik = lo[..., 0] < np.percentile(lo[..., 0], 10)
    siyah = np.percentile(img.mean(-1), 1) * 255
    cO = np.hypot(lo[..., 1], lo[..., 2]).mean(); cI = np.hypot(li[..., 1], li[..., 2]).mean()
    an = ayrinti(k.lab(k.s2l(nr))[..., 0]); ai = ayrinti(li[..., 0])
    korunan = float((an * ai).sum() / (an * an).sum())
    print(f'{ad:14s} kaba ΔE ort {de.mean():.4f} p95 {np.percentile(de,95):.4f} | karanlıkta L farkı '
          f'{(li[...,0]-lo[...,0])[karanlik].mean():+.4f} | siyah(p1) {siyah:5.1f}/255 | doygunluk {cI/cO:.3f}x | '
          f'NR ayrıntısı korunan {korunan:.3f}')


def main(yol):
    o = np.asarray(Image.open(yol).convert('RGB').resize((1280, 720), Image.LANCZOS), dtype=np.float64) / 255
    lab = k.lab(k.s2l(o))
    lab[..., 0] = 0.05 + 0.95 * lab[..., 0]                 # siyah kaldırma
    lab[..., 1:] *= 1.25                                   # doygunluk
    lab[..., 1] += 0.012; lab[..., 2] += 0.02              # sıcak kayma
    nr = np.clip(k.l2s(k.unlab(lab)), 0, 1)
    nr = np.clip(nr + 0.8 * ayrinti(nr, 2), 0, 1)           # ayrıntı vurgusu (NR'nin istenen etkisi)
    olc('yapay NR', o, nr, nr)
    for t, r in ((1, 1), (0.5, 0.5), (1, 0)):
        out = k.koru(o, nr, ton=t, renk=r, dither_levels=0)
        olc(f'koruma {t}/{r}', o, out, nr)
    out = k.koru(o, nr, 1, 1, 255)
    q = np.round(out * 255) / 255
    olc('koruma+dither', o, q, nr)


if __name__ == '__main__':
    main(sys.argv[1])
