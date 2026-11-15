#!/usr/bin/env python3
"""Iki ekran goruntusu arasindaki renk farkini OKLab dE ile olcer.
Kullanim: renk-olcum.py referans.png test.png [fark.png]
Ayni kare, ayni cozunurluk gerekir (oyunu duraklatip mod kapali/acik cek). SDR sRGB varsayilir.
dE burada OKLab Oklid uzakligi x100: ~1 fark edilmez, 2-5 yan yana gorulur, >5 belirgin."""
import sys
import numpy as np
from PIL import Image

def oklab(path):
    rgb = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64) / 255.0
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    m1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                   [0.2119034982, 0.6806995451, 0.1073969566],
                   [0.0883024619, 0.2817188376, 0.6299787005]])
    m2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                   [1.9779984951, -2.4285922050, 0.4505937099],
                   [0.0259040371, 0.7827717662, -0.8086757660]])
    return np.cbrt(lin @ m1.T) @ m2.T

def main():
    if len(sys.argv) < 3:
        print(__doc__); return 2
    a, b = oklab(sys.argv[1]), oklab(sys.argv[2])
    if a.shape != b.shape:
        print(f"HATA: boyutlar farkli {a.shape[1]}x{a.shape[0]} / {b.shape[1]}x{b.shape[0]}"); return 1
    d = b - a
    de = np.sqrt((d ** 2).sum(-1)) * 100
    chroma = lambda x: np.hypot(x[..., 1], x[..., 2])
    print(f"ortalama dE {de.mean():.2f} | medyan {np.median(de):.2f} | %95 {np.percentile(de,95):.2f} | en yuksek {de.max():.2f}")
    print(f"dE>2 piksel orani %{(de>2).mean()*100:.1f} | dE>5 %{(de>5).mean()*100:.1f}")
    print(f"parlaklik kaymasi (L) {d[...,0].mean()*100:+.2f} | doygunluk kaymasi {(chroma(b)-chroma(a)).mean()*100:+.2f}")
    print(f"yesil-kirmizi kaymasi (a) {d[...,1].mean()*100:+.2f} | mavi-sari kaymasi (b) {d[...,2].mean()*100:+.2f}")
    if len(sys.argv) > 3:
        Image.fromarray(np.clip(de * 25.5, 0, 255).astype(np.uint8)).save(sys.argv[3])
        print("fark haritasi:", sys.argv[3], "(beyaz = dE 10 ve ustu)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
