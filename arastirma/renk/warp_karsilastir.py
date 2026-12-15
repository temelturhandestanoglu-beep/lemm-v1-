#!/usr/bin/env python3
"""GoruntuKoruma.h'nin WARP üstündeki çıktısını işlemci karşılığıyla (koruma_ref.py) karşılaştırır.

Kullanım: python3 -I warp_karsilastir.py <goruntu_koruma_warp.exe> <çalışma klasörü>
Sentetik, hareket eden bir sahne kurar (geçişler, kenarlar, renkli alanlar, sabit bir HUD kutusu), yapay bir NR kayması
uygular, exe'yi üç durumda çalıştırır ve sınar:
  A. ton=1 renk=1: çıktı işlemci karşılığına eşit (en fazla 2/255)
  B. yalnız dither: çıktı - NR farkı ±0.5/255 içinde (+ FP16 yuvarlaması), ortalaması ~0, gerçekten gürültü var
  C. yalnız HUD, 12 kare kamera kayarken: HUD yazısında çıktı = oyunun karesi, HUD kutusundan uzakta çıktı = NR
     (düz alanlar, kayan sahnede değişmese de, HUD sayılmaz)
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import koruma_ref as k  # noqa: E402

W, H = 320, 192


def sahne(kayma):
    y, x = np.mgrid[0:H, 0:W].astype(np.float64)
    x = x + kayma
    y = y + kayma * 2 / 3
    r = 0.5 + 0.45 * np.sin(x / 23.0) * np.cos(y / 31.0)
    g = np.clip(x / 400.0, 0, 1)
    b = 0.3 + 0.3 * ((np.floor(x / 16) + np.floor(y / 16)) % 2)
    img = np.stack([r, g, b], -1)
    img[(x % 97 < 30) & (y > 120)] = [0.02, 0.02, 0.03]            # koyu bölgeler
    img[(x % 131 < 20) & (y < 60)] = [0.85, 0.2, 0.15]             # doygun kırmızı
    img[150:180, 10:90] = [0.95, 0.9, 0.2]                         # HUD kutusu (kaymaz)
    yazi = img[160:170, 20:80]
    yazi[:, ::2] = [0.1, 0.1, 0.1]                                 # HUD içinde yazı: ince çizgiler
    return np.clip(img, 0, 1)


def nr_yap(g):
    lab = k.lab(k.s2l(g))
    lab[..., 0] = 0.05 + 0.95 * lab[..., 0]
    lab[..., 1:] *= 1.25
    lab[..., 2] += 0.02
    return np.clip(k.l2s(k.unlab(lab)), 0, 1)


def q8(x):
    return np.round(np.clip(x, 0, 1) * 255) / 255


def yaz(d, ad, img):
    rgba = np.concatenate([np.round(np.clip(img, 0, 1) * 255), np.full(img.shape[:2] + (1,), 255)], -1)
    (d / ad).write_bytes(rgba.astype(np.uint8).tobytes())


def oku(d, i):
    a = np.frombuffer((d / f'cikis-{i:03d}.f16').read_bytes(), dtype=np.float16).reshape(H, W, 4)
    return a[..., :3].astype(np.float64)


def calistir(exe, d, n, ton, renk, hud, dither, mode=0):
    for f in d.glob('cikis-*'):
        f.unlink()
    r = subprocess.run([exe, str(d), str(W), str(H), str(n), str(ton), str(renk), str(hud), str(dither), str(mode)],
                       capture_output=True, text=True)
    print(r.stdout.strip(), r.stderr.strip())
    if r.returncode != 0:
        raise SystemExit(f'exe başarısız ({r.returncode})')


def main():
    global W, H
    exe, d = sys.argv[1], Path(sys.argv[2])
    d.mkdir(parents=True, exist_ok=True)
    kareler = [q8(sahne(3 * i)) for i in range(12)]
    nrler = [q8(nr_yap(g)) for g in kareler]
    for i, (g, n) in enumerate(zip(kareler, nrler)):
        yaz(d, f'giris-{i:03d}.rgba', g)
        yaz(d, f'nr-{i:03d}.rgba', n)
    hata = []

    calistir(exe, d, 1, 1, 1, 0, 0)
    gpu = oku(d, 0)
    ref = k.koru(kareler[0], nrler[0], 1, 1, 0)
    fark = np.abs(gpu - ref).max(-1) * 255
    print(f'A. renk+ton sadakati: işlemciyle fark ortalama {fark.mean():.3f}/255, en fazla {fark.max():.3f}/255')
    if fark.max() > 2.0:
        hata.append('A: GPU çıktısı işlemci karşılığından 2/255 fazla farklı')
    dE_once = np.linalg.norm(k.lab(k.s2l(nrler[0])) - k.lab(k.s2l(kareler[0])), axis=-1).mean()
    dE_sonra = np.linalg.norm(k.lab(k.s2l(np.clip(gpu, 0, 1))) - k.lab(k.s2l(kareler[0])), axis=-1).mean()
    print(f'   oyuna göre ΔE: NR {dE_once:.4f} -> koruma {dE_sonra:.4f}')
    if not dE_sonra < dE_once * 0.3:
        hata.append('A: koruma NR kaymasını yeterince geri çekmedi')

    calistir(exe, d, 1, 0, 0, 0, 1)
    gpu = oku(d, 0)
    f = (gpu - nrler[0]) * 255
    print(f'B. dither: fark ortalama {f.mean():+.3f}, std {f.std():.3f}, aralık [{f.min():.3f}, {f.max():.3f}] (/255)')
    # ±0.5 adım gürültü, artı çıktının FP16 yuvarlaması: 1'e yakın değerlerde FP16 aralığı 2^-11 = 0.125/255.
    if not (abs(f.mean()) < 0.05 and 0.2 < f.std() < 0.4 and f.min() > -0.5 - 0.13 and f.max() < 0.5 + 0.13):
        hata.append('B: dither gürültüsü beklenen aralıkta değil')

    calistir(exe, d, 12, 0, 0, 1, 0)
    gpu = oku(d, 11)
    hud = np.zeros((H, W), bool)
    hud[160:170, 20:80] = True                                     # yazı (her pikseli kenar üstünde)
    dis = np.ones((H, W), bool)
    dis[146:184, 6:94] = False
    fh = np.abs(gpu - kareler[11]).max(-1)[hud] * 255
    fd = np.abs(gpu - nrler[11]).max(-1)[dis] * 255
    print(f'C. HUD: kutuda oyunun karesinden fark en fazla {fh.max():.3f}/255; dışarıda NR\'den fark en fazla '
          f'{fd.max():.3f}/255')
    if fh.max() > 1.0:
        hata.append('C: HUD yazısında oyunun karesi geri konmadı')
    if fd.max() > 1.0:
        hata.append('C: HUD dışında NR değişti')
    # Odd edges and non-uniform colour. Exercise the 16x16 path on identical inputs.
    W, H = 323, 193
    g = q8(sahne(0))
    a = q8(nr_yap(g))
    for i in range(9):
        yaz(d, f'giris-{i:03d}.rgba', g)
        yaz(d, f'nr-{i:03d}.rgba', a)
    for mode in [0, 0]:
        k.BS = 16
        calistir(exe, d, 9, 1, 1, 0, 0, mode)
        assert np.max(np.abs(oku(d, 8) - k.koru(g, a, 1, 1, 0))) < 2/255
    k.BS = 16
    # The guard must back off on the very first code change, even without camera motion.
    for i in range(4):
        g = np.full((H, W, 3), 80/255)
        if i >= 2:
            g[40, 40] += 1/255
        yaz(d, f'giris-{i:03d}.rgba', g)
        yaz(d, f'nr-{i:03d}.rgba', np.full_like(g, (80 + i*3)/255))
    calistir(exe, d, 4, 0, 0, 0, 0, 18)
    assert abs(oku(d, 1)[40, 40, 0]*255 - 80.45) < .2
    assert abs(oku(d, 2)[42, 42, 0]*255 - 86) < .2
    assert abs(oku(d, 2)[43, 43, 0]*255 - 82.6) < .2
    assert abs(oku(d, 3)[43, 43, 0]*255 - 89) < .2
    g = np.full((H, W, 3), 12/255)
    g[:, 160:] = 190/255
    a = g.copy()
    a[:, :80] -= 8/255
    a[:, 160] += 14/255
    yaz(d, 'giris-000.rgba', g)
    yaz(d, 'nr-000.rgba', a)
    calistir(exe, d, 1, 0, 0, 0, 0, 8)
    # A single bright column added by NR to the 190 side of a 12/190 step.
    # The 2.1.9 limiter leaves 203.5. Both sides have zero exposure shift,
    # so the new full-confidence correction keeps only the two-code noise floor.
    expected = k.spatial(g, a, shadow=False)
    np.testing.assert_allclose(expected[:, 160] * 255, 203.5)
    expected[:, 160] = g[:, 160] + 2/255
    assert np.abs(oku(d, 0)-expected).max() < .2/255
    assert abs(oku(d, 0)[40, 40, 0]*255 - 4) < .2
    assert abs(oku(d, 0)[40, 160, 0]*255 - 192) < .2
    # Same NR answer, this time with a real specular peak in the input.
    # The bright-edge pass must now preserve the previous response everywhere.
    g[:, 160] = 196/255
    yaz(d, 'giris-000.rgba', g)
    calistir(exe, d, 1, 0, 0, 0, 0, 8)
    expected = k.spatial(g, a, shadow=False)
    assert np.abs(oku(d, 0)-expected).max() < .2/255
    assert abs(oku(d, 0)[40, 160, 0]*255 - 203.5) < .2
    # A dark, textured region must keep its NR detail even when halo protection is enabled.
    g[:, ::2] = 40/255
    g[:, 1::2] = 8/255
    a = g + 6/255
    yaz(d, 'giris-000.rgba', g)
    yaz(d, 'nr-000.rgba', a)
    calistir(exe, d, 1, 0, 0, 0, 0, 8)
    assert np.max(np.abs(oku(d, 0)-a)) < .2/255
    # HUD text changes by exactly one code after the mask has reached full confidence.
    for i in range(11):
        g = q8(sahne(i*3))
        if i == 10:
            g[160:170, 20:80] += 1/255
        yaz(d, f'giris-{i:03d}.rgba', g)
        yaz(d, f'nr-{i:03d}.rgba', np.full_like(g, .4))
    calistir(exe, d, 11, 0, 0, 1, 0)
    assert abs(oku(d, 9)[164, 40, 0]-26/255) < 1/255
    assert abs(oku(d, 10)[164, 40, 0]-.4) < 1/255
    # Alternate a small pulse on a stationary frame. Reject history after a cut.
    for i in range(32):
        yaz(d, f'giris-{i:03d}.rgba', np.full_like(g, .4))
        yaz(d, f'nr-{i:03d}.rgba', np.full_like(g, (100 + 4*(i%2))/255))
    calistir(exe, d, 32, 0, 0, 0, 0, 2)
    levels = np.array([oku(d, i)[20, 20, 0]*255 for i in range(32)])
    assert np.abs(np.diff(levels)).mean() < .5
    assert levels[-1] > 101
    # Reuse one guard for 32 cycles. Only phases 0 (after the first cycle) and 1 blend with history.
    W, H = 67, 47
    for i in range(256):
        yaz(d, f'giris-{i:03d}.rgba', np.full((H, W, 3), .4))
        yaz(d, f'nr-{i:03d}.rgba', np.full((H, W, 3), (100 + 4*(i%2))/255))
    calistir(exe, d, 256, 0, 0, 0, 0, 40)
    for i in range(256):
        expected = 100 + 4*(i % 2)
        if i % 8 == 1:
            expected = 100.6 if i == 1 else 103.49
        # When phase 7 clears all buffers, phase 0 follows the last valid phase 7 frame.
        if i and i % 8 == 0:
            expected = 103.4
        actual = oku(d, i)[:H-3, :W-5]
        assert np.isfinite(actual).all()
        assert np.max(np.abs(actual*255 - expected)) < .25, (i, actual[0, 0], expected)
    print('E. 256 frames: grid reuse, invalidation, missed frame, temporal toggle, resize and idle recovery OK')
    # 1440p software benchmark. Warm up once per process. The timer excludes disk and shader compilation.
    W, H = 2560, 1440
    for name, img in [('giris', kareler[0]), ('nr', nrler[0])]:
        yaz(d, name+'-000.rgba', np.tile(img, (8, 8, 1))[:H])
        for i in range(1, 4):
            (d / f'{name}-{i:03d}.rgba').write_bytes((d / (name+'-000.rgba')).read_bytes())
    for mode in [0, 0]:
        calistir(exe, d, 4, 1, 1, 0, 0, mode)
        assert np.isfinite(oku(d, 3)).all()
    print('D. 16x16, temporal, one-code motion, reset and halos OK')
    if hata:
        print('BAŞARISIZ:\n  ' + '\n  '.join(hata))
        sys.exit(1)
    print('WARP karşılaştırması geçti')


if __name__ == '__main__':
    main()
