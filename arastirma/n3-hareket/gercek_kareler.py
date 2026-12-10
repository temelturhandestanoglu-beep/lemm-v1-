#!/usr/bin/env python3
"""N3: gerçek oyun kareleriyle karşılaştırma (Pause kaydı: yalnız renk; Scroll Lock kaydı: renk + derinlik).

Gerçek karelerde doğru hareket bilinmez. Ölçüt fotometrik: önceki kare bulunan hareketle şimdiki kareye taşınır ve
ışıklılık farkına bakılır (küçük = hareket görüntüyü iyi açıklıyor). Hareketli nesne, HUD ve açığa çıkan bölgede
bu ölçüt doğru hareketi de cezalandırabilir; o yüzden ayrıca bloklar arası tutarlılık ve büyük hata oranı raporlanır.

Kullanım: python3 -I gercek_kareler.py <kayıt klasörü> [--fov 80.7]
  --fov: oyunun yatay görüş açısı (derece). Verilmezse kestirilir.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import n3_prototip as n  # noqa: E402


SILAH_ESIK = 0.1   # World at War kaydında silah 0.015 civarında, dünya 0.9 üstünde (klasik Z)


def yukle(klasor):
    kareler = sorted(Path(klasor).glob('kare-*.png'))
    return [np.asarray(Image.open(k), dtype=np.float32) / 255.0 for k in kareler]


def derinlik_yukle(klasor, h, w):
    """derinlik-NNN.png: 24-bit derinlik RGB'ye paketli, d = (R*65536 + G*256 + B) / 16777215. Yoksa None."""
    dosyalar = sorted(Path(klasor).glob('derinlik-*.png'))
    if not dosyalar:
        return None
    out = []
    for f in dosyalar:
        a = np.asarray(Image.open(f).convert('RGB'), dtype=np.uint32)
        d = (a[..., 0] * 65536 + a[..., 1] * 256 + a[..., 2]) / 16777215.0
        if d.shape != (h, w):   # oyunun derinlik tamponu renkten farklı boyutta olabilir
            d = np.asarray(Image.fromarray(d.astype(np.float32)).resize((w, h), Image.NEAREST))
        out.append(d)
    return out


def akis_renk(akis, olcek):
    """Hareketi renge çevirir: yön = ton, büyüklük = parlaklık."""
    import colorsys
    a = np.arctan2(akis[..., 1], akis[..., 0])
    m = np.clip(np.linalg.norm(akis, axis=-1) / olcek, 0, 1)
    h = (a + np.pi) / (2 * np.pi)
    rgb = np.zeros(akis.shape[:2] + (3,))
    hsv = np.stack([h, np.ones_like(h), m], -1)
    i = (hsv[..., 0] * 6).astype(int) % 6
    f = hsv[..., 0] * 6 - np.floor(hsv[..., 0] * 6)
    v = hsv[..., 2]
    p, q, t = v * 0, v * (1 - f), v * f
    for k, (r, g, b) in enumerate(((v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q))):
        sel = i == k
        rgb[sel] = np.stack([r[sel], g[sel], b[sel]], -1)
    return (rgb * 255).astype(np.uint8)


def main():
    klasor = sys.argv[1]
    fov = None
    if '--fov' in sys.argv:
        fov = float(sys.argv[sys.argv.index('--fov') + 1])
    kareler = yukle(klasor)
    h, w = kareler[0].shape
    n.H, n.W = h - h % (n.BS * 4), w - w % (n.BS * 4)
    derinlikler = derinlik_yukle(klasor, h, w)
    kareler = [k[:n.H, :n.W] for k in kareler]
    if derinlikler is not None:
        derinlikler = [d[:n.H, :n.W] for d in derinlikler]
    n.DERINLIKSIZ = derinlikler is None
    print('derinlik:', 'var (tam yöntem)' if derinlikler is not None else 'yok (yalnız kamera dönmesi)')
    f_tahmin = (n.W / 2) / math.tan(math.radians(fov) / 2) if fov else (n.W / 2) / math.tan(math.radians(70) / 2)
    rng = np.random.default_rng(1)
    dbuf = np.full((n.H, n.W), 0.5)
    uu, vv = np.meshgrid(np.arange(n.W, dtype=float), np.arange(n.H, dtype=float))
    onceki_th = None
    sonuc = {'blok': [], 'kamera': [], 'kamera_secilen': [], 'uyum': [], 'odak': [], 'buyuk_blok': [], 'buyuk_kamera': [],
             'ort_hareket_px': []}
    cikti = Path(klasor) / 'n3-sonuc'
    cikti.mkdir(exist_ok=True)
    for t in range(1, len(kareler)):
        cur, prev = kareler[t], kareler[t - 1]
        if derinlikler is not None:
            dbuf = derinlikler[t]
        blok, doku, sad0 = n.blok_akis_ince(cur, prev)
        bp = n.piksele(blok)
        tahmin = n.kamera_akisi(onceki_th, uu, vv, dbuf) if onceki_th is not None else n.kuresel_kayma(cur, prev)
        b1, _, sad1 = n.blok_akis_ince(cur, prev, tahmin=tahmin)
        blok2 = np.where((sad1 < sad0)[..., None], b1, blok)
        by, bx = blok2.shape[:2]
        vb, ub = np.meshgrid(np.arange(by) * n.BS + n.BS // 2, np.arange(bx) * n.BS + n.BS // 2, indexing='ij')
        # Görüş modeli (eldeki silah, derinlik < SILAH_ESIK) dünya kamerasıyla hareket etmez: kamera modeline girmez.
        silah = dbuf < SILAH_ESIK if derinlikler is not None else np.zeros_like(dbuf, bool)
        doku_k = np.where(dbuf[vb, ub] < SILAH_ESIK, 0.0, doku) if derinlikler is not None else doku
        th, oran = n.kamera_kestir(blok2, doku_k, dbuf[vb, ub], rng,
                                   f_tahmin=math.exp(onceki_th[6]) if onceki_th is not None else f_tahmin)
        if fov and th is not None:
            th[6] = math.log(f_tahmin)
        kk, sec, _ = n.kamera_kalinti(blok2, cur, prev, dbuf, th)
        kk = np.where(silah[..., None], n.piksele(blok2), kk)   # silah pikselleri blok hareketiyle
        sec = sec & ~silah
        if th is not None:
            onceki_th = th
        eb = n.blok_hata(cur, prev, bp)
        ek = n.blok_hata(cur, prev, kk)
        sonuc['blok'].append(float(eb.mean()))
        sonuc['kamera'].append(float(ek.mean()))
        sonuc['buyuk_blok'].append(float((eb > 0.05).mean()))
        sonuc['buyuk_kamera'].append(float((ek > 0.05).mean()))
        sonuc['kamera_secilen'].append(float(sec.mean()))
        sonuc['uyum'].append(oran)
        sonuc['odak'].append(math.degrees(2 * math.atan((n.W / 2) / math.exp(th[6]))) if th is not None else None)
        sonuc['ort_hareket_px'].append(float(np.linalg.norm(kk, axis=-1).mean()))
        if t in (1, len(kareler) // 2, len(kareler) - 1):
            olcek = max(4.0, float(np.percentile(np.linalg.norm(kk, axis=-1), 95)))
            yan = np.concatenate([akis_renk(bp, olcek), akis_renk(kk, olcek)], 1)
            Image.fromarray(yan).save(cikti / f'akis-{t:03d}-blok-sol-kamera-sag.png')
    ozet = {k: (float(np.nanmean([x for x in v if x is not None])) if v else None) for k, v in sonuc.items()}
    print(json.dumps(ozet, indent=1, ensure_ascii=False))
    json.dump({'ozet': ozet, 'kare': sonuc}, open(cikti / 'sonuc.json', 'w'), indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()
