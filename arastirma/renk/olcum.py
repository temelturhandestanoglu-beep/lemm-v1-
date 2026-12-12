#!/usr/bin/env python3
"""NR öncesi/sonrası kare çiftlerinin ölçümü (Lemmylevni 2.1 kare kaydı, klasör <zaman>-nr).

Klasörde giris-NNN.png (oyunun karesi), nr-NNN.png (NR'nin cevabı), cikis-NNN.png (ekrana giden, koruma açıksa
korumadan sonra) vardır. Hepsi aynı karedir, birebir hizalı.

Ölçülenler (her biri giriş ile karşılaştırılır; nr ve cikis ayrı ayrı):
- siyah seviyesi: parlaklığın %1 ve %0.1 yüzdelikleri (0-255)
- ton eğrisi: girişin parlaklık dilimlerinde (karanlık / orta / parlak) ortalama parlaklık farkı
- doygunluk: OKLab kroma oranı, dilim dilim; ton kayması: renkli piksellerde ortalama açı farkı (derece)
- kaba renk farkı: 8 piksel bulanık OKLab ΔE ortalaması ve p95 (NR'nin genel kayması; ayrıntı hariç)
- ayrıntı: 2 piksellik yüksek frekans enerjisi oranı (NR'nin eklediği ayrıntı)
- bantlaşma: girişte yumuşak geçişli bölgelerde, çıktının komşu pikseller arası tam 1/255 basamak oranı
- HUD: bütün karelerde girişte hiç değişmeyen ve çevresi değişen pikseller; orada çıktı girişten ne kadar farklı
- titreşim: girişte değişmeyen piksellerde çıktının kareden kareye değişimi
- hale: girişin güçlü kenarları çevresinde çıktının, girişin 5x5 yerel en küçük..en büyük aralığını aşması

Kullanım: python3 -I olcum.py <klasör> [--json çıktı.json]
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, binary_erosion, binary_dilation

sys.path.insert(0, str(Path(__file__).resolve().parent))
import koruma_ref as k  # noqa: E402


def oku(yol):
    return np.asarray(Image.open(yol).convert('RGB'), dtype=np.float64) / 255


def luma(x):
    return x @ np.array([0.2126, 0.7152, 0.0722])


def olc(giris, cikti, statik=None, hud=None):
    lg, lc = luma(giris), luma(cikti)
    ag, ac = k.lab(k.s2l(giris)), k.lab(k.s2l(cikti))
    r = {}
    r['siyah_p1'] = float(np.percentile(lc, 1) * 255)
    r['siyah_p01'] = float(np.percentile(lc, 0.1) * 255)
    r['giris_siyah_p1'] = float(np.percentile(lg, 1) * 255)
    r['giris_siyah_p01'] = float(np.percentile(lg, 0.1) * 255)
    q = np.percentile(ag[..., 0], [20, 80])
    dilim = {'karanlik': ag[..., 0] <= q[0], 'orta': (ag[..., 0] > q[0]) & (ag[..., 0] < q[1]),
             'parlak': ag[..., 0] >= q[1]}
    cg, cc = np.hypot(ag[..., 1], ag[..., 2]), np.hypot(ac[..., 1], ac[..., 2])
    for ad, m in dilim.items():
        r[f'parlaklik_farki_{ad}'] = float((lc[m] - lg[m]).mean() * 255)
        r[f'doygunluk_orani_{ad}'] = float(cc[m].mean() / max(cg[m].mean(), 1e-6))
    renkli = (cg > 0.03) & (cc > 0.03)
    if renkli.any():
        d = np.angle(np.exp(1j * (np.arctan2(ac[..., 2], ac[..., 1]) - np.arctan2(ag[..., 2], ag[..., 1]))))
        r['ton_kaymasi_derece'] = float(np.degrees(d[renkli]).mean())
        r['ton_kaymasi_mutlak_derece'] = float(np.degrees(np.abs(d[renkli])).mean())
    de = np.linalg.norm(gaussian_filter(ac, (8, 8, 0)) - gaussian_filter(ag, (8, 8, 0)), axis=-1)
    r['kaba_dE_ort'] = float(de.mean())
    r['kaba_dE_p95'] = float(np.percentile(de, 95))
    yg = ag[..., 0] - gaussian_filter(ag[..., 0], 2)
    yc = ac[..., 0] - gaussian_filter(ac[..., 0], 2)
    r['ayrinti_orani'] = float(np.sqrt((yc ** 2).mean() / max((yg ** 2).mean(), 1e-12)))
    # yumuşak bölge: girişin bulanık gradyanı küçük ama sıfır değil
    gy, gx = np.gradient(gaussian_filter(lg, 3))
    yumusak = (np.hypot(gx, gy) > 0.0005) & (np.hypot(gx, gy) < 0.004)
    if yumusak.sum() > 1000:
        c8 = np.round(lc * 255)
        basamak = (np.abs(np.diff(c8, axis=1)) == 1)[:, :] & yumusak[:, 1:]
        r['bant_basamak_orani'] = float(basamak.sum() / yumusak[:, 1:].sum())
        g8 = np.round(lg * 255)
        r['giris_bant_basamak_orani'] = float(((np.abs(np.diff(g8, axis=1)) == 1) & yumusak[:, 1:]).sum()
                                              / yumusak[:, 1:].sum())
    # hale: girişin güçlü kenarları çevresinde, çıktının girişin yerel aralığını (5x5 en küçük..en büyük) aşması
    from scipy.ndimage import maximum_filter, minimum_filter
    gy2, gx2 = np.gradient(lg)
    kenar = binary_dilation(np.hypot(gx2, gy2) > 0.08, iterations=3)
    if kenar.sum() > 1000:
        ust, alt = maximum_filter(lg, 5), minimum_filter(lg, 5)
        asim = (np.maximum(lc - ust, 0) + np.maximum(alt - lc, 0))[kenar] * 255
        r['hale_ort_255'] = float(asim.mean())
        r['hale_4ustu_orani'] = float((asim > 4).mean())
        r['hale_parlak_yan_255'] = float(np.maximum(lc - ust, 0)[kenar].mean() * 255)
        r['hale_koyu_yan_255'] = float(np.maximum(alt - lc, 0)[kenar].mean() * 255)
    if hud is not None and hud.sum() > 50:
        r['hud_piksel'] = int(hud.sum())
        r['hud_fark_255'] = float(np.abs(cikti - giris).max(-1)[hud].mean() * 255)
    return r


def main():
    klasor = Path(sys.argv[1])
    gir = sorted(klasor.glob('giris-*.png'))
    if not gir:
        raise SystemExit('giris-*.png yok: ' + str(klasor))
    G = [oku(f) for f in gir]
    N = [oku(klasor / f.name.replace('giris', 'nr')) for f in gir]
    C = [oku(klasor / f.name.replace('giris', 'cikis')) for f in gir]
    # HUD: her karede girişte değişmeyen, ama karenin çoğu değişirken
    hud = None
    if len(G) >= 2:
        sabit = np.ones(G[0].shape[:2], bool)
        degisen = []
        for a, b in zip(G, G[1:]):
            d = np.abs(a - b).max(-1) >= .5 / 255
            sabit &= ~d
            degisen.append(d.mean())
        if np.mean(degisen) > 0.3:
            hud = binary_erosion(sabit, iterations=1)
    sonuc = {'kare': len(G), 'kamera_hareketli': bool(hud is not None), 'nr': [], 'cikis': []}
    for g, n, c in zip(G, N, C):
        sonuc['nr'].append(olc(g, n, hud=hud))
        sonuc['cikis'].append(olc(g, c, hud=hud))
    # titreşim: girişte iki kare arası değişmeyen piksellerde çıktının değişimi
    for ad, X in (('nr', N), ('cikis', C)):
        t = []
        for i in range(1, len(G)):
            sab = np.abs(G[i] - G[i - 1]).max(-1) < .5 / 255
            if sab.sum() > 1000:
                t.append(float(np.abs(X[i] - X[i - 1]).max(-1)[sab].mean() * 255))
        sonuc[f'titresim_{ad}_255'] = float(np.mean(t)) if t else None
    ozet = {}
    for ad in ('nr', 'cikis'):
        anahtarlar = sonuc[ad][0].keys()
        ozet[ad] = {a: float(np.mean([x[a] for x in sonuc[ad] if a in x])) for a in anahtarlar}
    sonuc['ozet'] = ozet
    for ad in ('nr', 'cikis'):
        o = ozet[ad]
        print(f'== {ad} (girişe göre) ==')
        print(f"  siyah p1 {o['siyah_p1']:.1f}/255 (giriş {o['giris_siyah_p1']:.1f}), p0.1 {o['siyah_p01']:.1f} "
              f"(giriş {o['giris_siyah_p01']:.1f})")
        print(f"  parlaklık farkı: karanlık {o['parlaklik_farki_karanlik']:+.1f}, orta {o['parlaklik_farki_orta']:+.1f},"
              f" parlak {o['parlaklik_farki_parlak']:+.1f} (/255)")
        print(f"  doygunluk: karanlık {o['doygunluk_orani_karanlik']:.2f}x, orta {o['doygunluk_orani_orta']:.2f}x, "
              f"parlak {o['doygunluk_orani_parlak']:.2f}x")
        if 'ton_kaymasi_derece' in o:
            print(f"  ton kayması {o['ton_kaymasi_derece']:+.1f}° (mutlak {o['ton_kaymasi_mutlak_derece']:.1f}°)")
        print(f"  kaba renk farkı ΔE ort {o['kaba_dE_ort']:.4f}, p95 {o['kaba_dE_p95']:.4f}; ayrıntı "
              f"{o['ayrinti_orani']:.2f}x")
        if 'bant_basamak_orani' in o:
            print(f"  bantlaşma (1/255 basamak oranı, yumuşak bölge) {o['bant_basamak_orani']:.3f} "
                  f"(giriş {o['giris_bant_basamak_orani']:.3f})")
        if 'hale_ort_255' in o:
            print(f"  hale (kenar çevresinde girişin aralığını aşma) ort {o['hale_ort_255']:.2f}/255, 4/255 üstü "
                  f"{o['hale_4ustu_orani']*100:.1f}% (parlak yan {o['hale_parlak_yan_255']:.2f}, koyu yan "
                  f"{o['hale_koyu_yan_255']:.2f})")
        if 'hud_fark_255' in o:
            print(f"  HUD pikselleri {int(o['hud_piksel'])}: girişten ortalama fark {o['hud_fark_255']:.1f}/255")
        if sonuc[f'titresim_{ad}_255'] is not None:
            print(f"  titreşim (girişte sabit piksellerde) {sonuc[f'titresim_{ad}_255']:.2f}/255")
    if '--json' in sys.argv:
        json.dump(sonuc, open(sys.argv[sys.argv.index('--json') + 1], 'w'), indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()
