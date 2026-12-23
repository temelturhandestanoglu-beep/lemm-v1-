"""Ton ve renk eşleme: ürünün gölgelendiricisi (OptiScaler/dlssnr/amd/ToneMatch.h) D3D12 WARP üzerinde, ton_esleme.py'ye karşı.

x64 MSVC ortamında çalışır. --cpu yalnız sahneleri ve referansın kendi şartlarını denetler (Linux, NumPy yeter).
Sınır: 8 bitte hiçbir piksel referanstan 1 koddan, ortalama 0,1 koddan çok ayrılmaz; 10 bitte aynı oranlar.
WARP bir yazılım aygıtıdır. Buradaki hiçbir sayı ekran kartı hızı ya da oyun sonucu değildir.
"""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'seviye-esleme')]
import ton_esleme as T  # noqa: E402
import warp10_216 as on  # noqa: E402  (10 bitlik paket ve deneme programı uyarlaması)
import warp216 as sekiz  # noqa: E402  (sahneler, girdi dosyaları, deneme programını çalıştırma)

KUCUK = ((1, 1), (3, 5), (7, 9), (15, 17), (16, 16), (63, 65), (64, 64), (65, 63), (129, 71))


def derle(tmp, bit):
    kaynak = (sekiz.ROOT / 'tests/goruntu_koruma_warp.cpp').read_text(encoding='utf-8-sig')
    kaynak = kaynak.replace('../OptiScaler/dlssnr/amd/GoruntuKoruma.h', (sekiz.AMD / 'GoruntuKoruma.h').as_posix())
    kaynak = on.harness() if bit == 10 else kaynak
    (tmp / f'ton{bit}.cpp').write_text(kaynak, encoding='utf-8')
    subprocess.run(['cl', '/nologo', '/std:c++20', '/O2', '/EHsc', '/MT', '/utf-8', '/DNOMINMAX', '/I' + str(sekiz.AMD),
                    f'ton{bit}.cpp', f'/Fe:ton{bit}.exe', '/link', 'windowscodecs.lib'],
                   cwd=tmp, check=True, timeout=300, stdout=subprocess.DEVNULL)
    return tmp / f'ton{bit}.exe'


def referans(f, a, guc, tepe):
    k = 255 / tepe
    return T.esle(f.astype('f4') * k, a.astype('f4') * k, guc) / k


def karsilastir(ad, kareler, ciktilar, guc, tepe=255):
    birim, en, top, n = tepe / 255, 0., 0., 0
    for (f, a), o in zip(kareler, ciktilar, strict=True):
        h, w = o.shape[:2]
        r = referans(f[:h, :w], a[:h, :w], guc, tepe)
        x = o[..., :3].astype('f4') * tepe
        d = np.abs(x - r)
        assert np.abs(np.rint(x) - np.rint(r)).max() <= np.ceil(birim), (ad, guc, float(d.max()))
        en, top, n = max(en, float(d.max())), top + float(d.sum(dtype='f8')), n + d.size
    assert en <= birim and top / n <= .1 * birim, (ad, guc, en, top / n)
    h, w = kareler[0][0].shape[:2]
    print(f'PASS {ad} {w}x{h} x{len(kareler)} %{guc * 100:g}: en çok {en / birim:.3f}, ortalama {top / n / birim:.4f} kod', flush=True)


def on_bit(tmp, exe, kareler, guc):
    h, w = kareler[0][0].shape[:2]
    for i, (f, a) in enumerate(kareler):
        alfa = on.alpha_plane(h, w, i)
        on.packet(f, 3 - alfa).tofile(tmp / f'giris-{i:03d}.rgba')
        on.packet(a, alfa).tofile(tmp / f'nr-{i:03d}.rgba')
        (tmp / f'cikis-{i:03d}.f16').unlink(missing_ok=True)
    subprocess.run([exe, tmp, str(w), str(h), str(len(kareler)), '0', '0', '0', '0', '16', str(guc)], cwd=tmp, check=True,
                   timeout=900, stdout=subprocess.DEVNULL)
    c = [np.fromfile(tmp / f'cikis-{i:03d}.f16', '<f2').reshape(h, w, 4) for i in range(len(kareler))]
    for i, o in enumerate(c):
        assert np.isfinite(o).all()
        np.testing.assert_array_equal(np.rint(o[..., 3].astype('f4') * 3), on.alpha_plane(h, w, i))
    return c


def on_bit_kareler(h, w, tohum, n):
    buyuk = sekiz.canvas(h + 12, w + 24, tohum)
    r = []
    for i in range(n):
        f = np.rint(buyuk[i:i + h, 3 * i:3 * i + w] * 1023).astype(np.uint16)
        r.append((f, np.rint(sekiz.nr_like(f.astype('f4') / 1023) * 1023).astype(np.uint16)))
    return r


def ayrintili(h, w, tohum):
    """Gürültü dokulu, bölge bölge değişen kaymalı kare: komşu bölge ve kovaların bağları birbirinden uzak."""
    r = np.random.default_rng(tohum)
    y, x = np.mgrid[:h, :w].astype('f4')
    f = np.clip(sekiz.canvas(h, w, tohum) * 255 + r.normal(0, 9, (h, w, 1)), 0, 255)
    kayma = 26 * np.sin(x / 90 + 1)[..., None] * np.cos(y / 70)[..., None] * np.array([1, .8, .55], 'f4')
    a = np.clip(f * (.82 + .1 * np.sin(y / 120)[..., None]) + kayma, 0, 255)
    return np.rint(f).astype('u1'), np.rint(a).astype('u1')


def sartlar():
    """Referansın kendisi: durağan kaymalar tam geri gelir, değişmeyen resim aynı kalır, geniş ton yaklaşır, ayrıntı kalır."""
    for (f, a) in sekiz.controlled(97, 65, 5, 1):
        assert np.abs(np.rint(T.esle(f, a)) - f).max() <= 1        # gürültü üstünde ortak kayma
    f = np.random.default_rng(3).integers(0, 256, (130, 201, 3), 'u1')
    assert np.array_equal(np.rint(T.esle(f, f)), f)
    a = np.clip(f * .7 + 11, 0, 255).astype('u1')
    assert np.array_equal(T.esle(f, a, 0), a.astype('f4'))
    kutu = lambda z: z[:352, :640].reshape(22, 16, 40, 16, 3).mean((1, 3))
    ince = lambda z: ((z - sekiz.box3(z)) @ T.LUMA)[8:-8, 8:-8]
    for f, a in sekiz.sequence(367, 643, 5, 2):
        f, a = f.astype('f4'), a.astype('f4')
        o = np.rint(T.esle(f, a))
        once, sonra = (np.abs(kutu(z - f)).mean() for z in (a, o))
        pay = (ince(o) * ince(a)).sum() / (ince(a) ** 2).sum()
        assert sonra < .5 * once and pay > .97, (once, sonra, pay)
        print(f'PASS referans: geniş kayma {once:.2f} -> {sonra:.2f} kod, NR ayrıntısının payı {pay:.3f}', flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--cpu', action='store_true')
    sartlar()
    if p.parse_args().cpu:
        return
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        exe, exe10 = derle(tmp, 8), derle(tmp, 10)
        for w, h in KUCUK:
            k = [ayrintili(h, w, w + h + i) for i in range(2)]
            sekiz.write_inputs(tmp, k)
            karsilastir('küçük', k, sekiz.run_one(exe, tmp, w, h, 0, 1., 2, 0), 1.)
        for w, h, n in ((643, 367, 4), (2560, 1440, 2), (3840, 2160, 1)):
            for ad, k in (('kayan', sekiz.sequence(h, w, 7, n)), ('dokulu', [ayrintili(h, w, 40 + i) for i in range(n)])):
                sekiz.write_inputs(tmp, k)
                for guc in (1., .35) if w < 3840 else (1.,):
                    c = sekiz.run_one(exe, tmp, w, h, 0, guc, n, 0)
                    karsilastir(ad, k, c, guc)
            # Eski iki sahne ayarı da istenirse yerlerini eşleme alır: çıktı bit bit aynı.
            eski = sekiz.run_one(exe, tmp, w, h, 65536, guc, n, 0)
            assert all(x.tobytes() == y.tobytes() for x, y in zip(c, eski, strict=True))
        # Kesme, boş kareler, geçersiz geçmiş, boyut değişimi. Her kare gürültü: zamansal koruma hiçbir pikseli duran saymaz.
        k = sekiz.controlled(643, 367, 93, 8)
        sekiz.write_inputs(tmp, k)
        for mod in (131072 | 16, 32 | 2):
            c = sekiz.run_one(exe, tmp, 643, 367, mod, 1., 8, 0)
            sec = [i for i in range(8) if mod != (32 | 2) or i != 1]
            karsilastir(f'geçiş {mod}', [k[i] for i in sec], [c[i] for i in sec], 1.)
        for w, h, n in ((33, 31, 2), (643, 367, 4), (2560, 1440, 1)):
            k = on_bit_kareler(h, w, w + h, n)
            for guc in (1., .5):
                karsilastir('10 bit', k, on_bit(tmp, exe10, k, guc), guc, 1023)
    print('PASS ton ve renk eşleme: WARP, sayısal referansla her pikselde 1 kod içinde')


if __name__ == '__main__':
    main()
