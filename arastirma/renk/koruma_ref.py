#!/usr/bin/env python3
"""Lemmylevni görüntü koruması: GPU gölgelendiricisinin (OptiScaler/dlssnr/amd/GoruntuKoruma.h) işlemci karşılığı.

Girdi: orijinal kare ve NR çıktısı (ikisi de ekran kodlamasında, sRGB, 0..1).
1. Renk sadakati: OKLab'da 16x16 blok ortalamaları; NR'nin kaba ölçekteki L (ton/siyah) ve a,b (renk) farkı
   orijinale doğru geri çekilir, orijinalin L'sine göre kenar duyarlı (joint bilateral) büyütülerek. İnce ayrıntı kalır.
2. HUD koruması: kamera hareket ederken (karenin çoğu değişirken) değişmeyen ve kenar üstündeki pikseller HUD
   sayılır (düz alanlar hareket ederken de aynı kalır, sayılmaz); maske birikir, değişince hızla söner; 3x3
   genişletilir; o piksellerde orijinal geri konur.
3. Bantlaşma önleme: 8 bite yazmadan önce ±0.5 LSB iç içe gradyan gürültüsü (IGN).
"""
import numpy as np

BS = 16


def s2l(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def l2s(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
               [0.2119034982, 0.6806995451, 0.1073969566],
               [0.0883024619, 0.2817188376, 0.6299787005]])
M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
               [1.9779984951, -2.4285922050, 0.4505937099],
               [0.0259040371, 0.7827717662, -0.8086757660]])
M1i = np.linalg.inv(M1)
M2i = np.linalg.inv(M2)


def lab(lin):
    lms = lin @ M1.T
    return np.cbrt(np.maximum(lms, 0)) @ M2.T


def unlab(L):
    lms = (L @ M2i.T) ** 3
    return lms @ M1i.T


def bloklar(x):
    h, w = x.shape[:2]
    bh, bw = (h + BS - 1) // BS, (w + BS - 1) // BS
    out = np.zeros((bh, bw) + x.shape[2:])
    for j in range(bh):
        for i in range(bw):
            out[j, i] = x[j * BS:(j + 1) * BS, i * BS:(i + 1) * BS].reshape(-1, *x.shape[2:]).mean(0)
    return out


def guided(delta_s, guide_s, guide, sigma=0.1):
    """delta_s (bh,bw,3) blok farkını, guide (orijinal L) ile kenar duyarlı piksele büyütür (2x2 komşu)."""
    h, w = guide.shape
    bh, bw = guide_s.shape
    y, x = np.mgrid[0:h, 0:w]
    fx = (x + 0.5) / BS - 0.5
    fy = (y + 0.5) / BS - 0.5
    x0 = np.floor(fx).astype(int); y0 = np.floor(fy).astype(int)
    tx = fx - x0; ty = fy - y0
    acc = np.zeros((h, w, 3)); ws = np.zeros((h, w))
    for dy, wy in ((0, 1 - ty), (1, ty)):
        for dx, wx in ((0, 1 - tx), (1, tx)):
            bx = np.clip(x0 + dx, 0, bw - 1); by = np.clip(y0 + dy, 0, bh - 1)
            g = guide_s[by, bx]
            wr = np.exp(-((guide - g) ** 2) / (2 * sigma * sigma)) + 1e-3
            wgt = wx * wy * wr
            acc += wgt[..., None] * delta_s[by, bx]
            ws += wgt
    return acc / ws[..., None]


def ign(h, w):
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    return np.modf(52.9829189 * np.modf(0.06711056 * x + 0.00583715 * y)[0])[0]


def koru(orig, nr, ton=1.0, renk=1.0, dither_levels=255, sigma=0.1):
    lo, ln = lab(s2l(orig)), lab(s2l(nr))
    so, sn = bloklar(lo), bloklar(ln)
    d = guided(so - sn, so[..., 0], lo[..., 0], sigma)
    out = ln + d * np.array([ton, renk, renk])
    rgb = l2s(unlab(out))
    if dither_levels:
        rgb = rgb + (ign(*rgb.shape[:2])[..., None] - 0.5) / dither_levels
    return np.clip(rgb, 0, 1)


def hud_maske(onceki_maske, orig, onceki, hareket_var):
    """Kamera hareket ederken: değişen piksel sıfırlanır, değişmeyen ve kenarda olan +1/8, düz ve değişmeyen aynen kalır."""
    changed = np.abs(orig - onceki).max(-1) >= .5 / 255
    p = np.pad(orig, ((1, 1), (1, 1), (0, 0)), mode='edge')
    e = np.zeros(orig.shape[:2])
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        n = p[1 + dy:1 + dy + orig.shape[0], 1 + dx:1 + dx + orig.shape[1]]
        e = np.maximum(e, np.abs(n - orig).max(-1))
    return np.where(changed, 0.0,
                    np.where(hareket_var & (e >= 5.5 / 255), np.minimum(1, onceki_maske + 1 / 8), onceki_maske))


def spatial(frame, answer, shadow=True, halo=True):
    """Bounded SDR shadow and edge corrections, before temporal filtering."""
    y, z = (x @ np.array([.2126, .7152, .0722]) for x in (frame, answer))
    def smooth(a, b, x):
        u = np.clip((x - a) / (b - a), 0, 1)
        return u * u * (3 - 2 * u)
    delta = np.zeros_like(y)
    p = np.pad(y, 2, mode='edge')
    v = np.lib.stride_tricks.sliding_window_view(p, (5, 5))
    lo, hi = v.min((-2, -1)), v.max((-2, -1))
    if shadow:
        d = y - z
        weight = (1-smooth(.055, .18, y))*(1-smooth(.035, .08, hi-lo))
        delta += weight*np.clip(d-np.clip(d, -1/255, 1/255), -2/255, 2/255)
    if halo:
        excess = z-np.clip(z, lo-3/255, hi+3/255)
        delta -= smooth(.08, .20, hi-lo)*np.clip(.5*excess, -.5/255, .5/255)
    return np.clip(answer+np.clip(delta, -2/255, 2/255)[..., None], 0, 1)
