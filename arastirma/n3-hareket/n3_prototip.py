#!/usr/bin/env python3
"""N3 prototipi: kamera + kalıntı hareket alanı (Lemmylevni 2.1 araştırması).

Yapay sahnelerde kamera ve nesne hareketi bilindiği için gerçek hareket (ground truth) hesaplanabilir.
İki yöntem karşılaştırılır:

  blok  : 8x8 blok, üç katlı ışıklılık piramidi, SAD araması, alt piksel düzeltmesi. FidelityFX Optical Flow'un
          yaklaşımına benzer (blok tabanlı, ışıklılık piramidi) ama onun kendisi değildir; AMD'nin shader'ı burada
          çalıştırılmadı.
  kamera: aynı blok hareketinden, derinlik tamponuyla kameranın dönmesi, ötelenmesi, odak uzaklığı ve derinlik
          dönüşümü RANSAC + Gauss-Newton ile kestirilir. Kamera modeline uyan bloklarda piksel başına hareket
          derinlikten hesaplanır; uymayanlarda (hareketli nesne, HUD) blok hareketi kalır.

Hareket yönü OpenNR ile aynı: önceki konum eksi şimdiki konum, piksel.
Hiçbir şey GPU'da çalışmaz; süreler burada ölçülmez.
"""
import argparse
import json
import math
import numpy as np

np.seterr(all='ignore')

W, H = 480, 272
GUDUMLU = True   # blok aramasını önceki karenin kamera modelinden başlat
DERINLIKSIZ = False   # True: oyun derinlik vermiyor; yalnız kameranın dönmesi ve odak (öteleme kalıntıya kalır)
BS = 8
LIM = 160
NEAR, FAR = 0.1, 1000.0
FOV_H = math.radians(70.0)
F_TRUE = (W / 2) / math.tan(FOV_H / 2)


# ---------------------------------------------------------------- sahne

class Sahne:
    def __init__(self, kutular, desen, hareketli=None):
        self.kutular = [(np.array(a, float), np.array(b, float)) for a, b in kutular]
        self.desen = desen            # 'doku' ya da 'duz'
        self.hareketli = hareketli    # (kutu indisi, kare başına hız) ya da None

    def kutular_t(self, t):
        out = []
        for i, (a, b) in enumerate(self.kutular):
            if self.hareketli and self.hareketli[0] == i:
                v = np.array(self.hareketli[1], float) * t
                out.append((a + v, b + v))
            else:
                out.append((a, b))
        return out


def oda(desen='doku', hareketli=None):
    k = [
        ((-20, -1, -20), (20, 0, 20)),        # zemin (üst yüzü y=0)
        ((-20, 0, 12), (20, 6, 13)),          # arka duvar
        ((-13, 0, -20), (-12, 6, 20)),        # sol duvar
        ((12, 0, -20), (13, 6, 20)),          # sağ duvar
        ((-3, 0, 5), (-1, 2, 7)),             # kutular
        ((1.5, 0, 3), (2.5, 1, 4)),
        ((-6, 0, 8), (-4, 3.5, 9)),
        ((4, 0, 7), (6.5, 2.5, 8.5)),
        ((-0.5, 0, 2.5), (0.5, 1.2, 3.5)),    # 8: hareket edebilen kutu
    ]
    return Sahne(k, desen, hareketli)


def rot(yaw, pitch):
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    return ry @ rx   # kameradan dünyaya


def isinlar(f=F_TRUE, ox=0.0, oy=0.0):
    u = np.arange(W) + 0.5 + ox - W / 2
    v = np.arange(H) + 0.5 + oy - H / 2
    uu, vv = np.meshgrid(u, v)
    # kamera: x sağ, y aşağı, z ileri; dünya: y yukarı
    return np.stack([uu / f, -vv / f, np.ones_like(uu)], -1)


def _isin_izle(sahne, t, poz, ox=0.0, oy=0.0):
    C, Rcw = poz
    d = isinlar(ox=ox, oy=oy) @ Rcw.T
    o = C
    tmin = np.full((H, W), np.inf)
    oid = np.full((H, W), -1)
    for i, (a, b) in enumerate(sahne.kutular_t(t)):
        inv = 1.0 / d
        t1 = (a - o) * inv
        t2 = (b - o) * inv
        tn = np.nanmax(np.minimum(t1, t2), -1)
        tf = np.nanmin(np.maximum(t1, t2), -1)
        hit = (tn <= tf) & (tf > 0) & (tn > 1e-4)
        closer = hit & (tn < tmin)
        tmin = np.where(closer, tn, tmin)
        oid = np.where(closer, i, oid)
    return o + d * tmin[..., None], tmin, oid


def _doku(sahne, t, X, oid):
    P = X.copy()
    if sahne.hareketli:
        m = oid == sahne.hareketli[0]
        P[m] -= np.array(sahne.hareketli[1]) * t
    if sahne.desen == 'doku':
        Q = P * 2 + 0.237   # yüzeyler tam sayı koordinatta; kayma olmazsa dama deseni kareden kareye titrer
        g = (np.floor(Q[..., 0]) + np.floor(Q[..., 1]) + np.floor(Q[..., 2])) % 2
        n = np.sin(P[..., 0] * 3.1) * np.sin(P[..., 2] * 2.3 + P[..., 1] * 1.7) + 0.5 * np.sin(P[..., 0] * 7.0 + P[..., 2] * 5.0)
        lum = 0.35 + 0.25 * g + 0.12 * n + 0.04 * oid
    else:
        lum = 0.45 + 0.03 * oid + 0.03 * np.sin(P[..., 0] * 0.6 + P[..., 1] * 0.4) + 0.03 * np.cos(P[..., 2] * 0.5)
    return np.where(np.isfinite(lum), np.clip(lum, 0, 1), 0.8)   # 0.8: gökyüzü


def ciz(sahne, t, poz):
    """Kare t: renk (ışıklılık, 4 örnekli kenar yumuşatma), görünür z, dünya noktası, nesne kimliği (piksel merkezi)."""
    X, z, oid = _isin_izle(sahne, t, poz)
    lum = np.zeros((H, W))
    for ox, oy in ((-0.25, -0.25), (0.25, -0.25), (-0.25, 0.25), (0.25, 0.25)):
        Xs, _, ids = _isin_izle(sahne, t, poz, ox, oy)
        lum += 0.25 * _doku(sahne, t, Xs, ids)
    return lum.astype(np.float32), z, X, oid


def derinlik_tamponu(z, ters=False):
    """D3D tipi sonlu derinlik d = f/(f-n) * (1 - n/z); ters=True: ters Z, sonsuz uzak düzlem, d = n/z."""
    if ters:
        return NEAR / z
    return FAR / (FAR - NEAR) * (1.0 - NEAR / z)


def projeksiyon(Xw, poz, f=F_TRUE):
    C, Rcw = poz
    Xc = (Xw - C) @ Rcw          # dünyadan kameraya: R^T (X - C)
    u = f * Xc[..., 0] / Xc[..., 2] + W / 2 - 0.5
    v = -f * Xc[..., 1] / Xc[..., 2] + H / 2 - 0.5
    return u, v, Xc[..., 2]


def gercek_hareket(sahne, t, poz_t, poz_o, X, oid, z_onceki):
    Xo = X.copy()
    if sahne.hareketli:
        m = oid == sahne.hareketli[0]
        Xo[m] -= np.array(sahne.hareketli[1])
    u, v, zc = projeksiyon(Xo, poz_o)
    uu, vv = np.meshgrid(np.arange(W, dtype=float), np.arange(H, dtype=float))
    akis = np.stack([u - uu, v - vv], -1)
    # açığa çıkan bölge: önceki karede o noktanın önünde başka yüzey var
    ui = np.clip(np.round(u).astype(int), 0, W - 1)
    vi = np.clip(np.round(v).astype(int), 0, H - 1)
    disari = (u < 0) | (u > W - 1) | (v < 0) | (v > H - 1) | (zc <= 0)
    ortulu = z_onceki[vi, ui] < zc * 0.995 - 0.02
    gecerli = ~disari & ~ortulu & np.isfinite(akis).all(-1)
    return akis, gecerli


# ---------------------------------------------------------------- blok eşleştirme

def kucult(img):
    return 0.25 * (img[0::2, 0::2] + img[1::2, 0::2] + img[0::2, 1::2] + img[1::2, 1::2])


def blok_ara(cur, prev, bs, ilk, r):
    """Her blok için önceki karede en iyi kayma (SAD), ilk tahminin çevresinde ±r. Kayma = önceki - şimdiki."""
    h, w = cur.shape
    by, bx = h // bs, w // bs
    pad = r + LIM + 4
    P = np.pad(prev, pad, mode='edge')
    ci = cur[:by * bs, :bx * bs].reshape(by, bs, bx, bs)
    en_iyi = np.full((by, bx), np.inf)
    sonuc = ilk.copy()
    maliyet = {}
    yy, xx = np.meshgrid(np.arange(by) * bs, np.arange(bx) * bs, indexing='ij')
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            oy = np.clip(np.round(ilk[..., 1]).astype(int) + dy, -LIM, LIM)
            ox = np.clip(np.round(ilk[..., 0]).astype(int) + dx, -LIM, LIM)
            # blok başına farklı kayma: dizinleme ile topla
            sy = (yy + oy + pad)[:, :, None, None] + np.arange(bs)[None, None, :, None]
            sx = (xx + ox + pad)[:, :, None, None] + np.arange(bs)[None, None, None, :]
            blk = P[sy, sx]                                  # by, bx, bs, bs
            sad = np.abs(blk - ci.transpose(0, 2, 1, 3)).sum((2, 3))
            maliyet[(dy, dx)] = sad
            daha = sad < en_iyi
            en_iyi = np.where(daha, sad, en_iyi)
            sonuc = np.where(daha[..., None], np.stack([ox, oy], -1).astype(float), sonuc)
    return sonuc, en_iyi, maliyet


def sad_at(cur, prev, vec):
    """Blok başına verilen tam sayı kaymada SAD (kayma = önceki - şimdiki)."""
    h, w = cur.shape
    by, bx = h // BS, w // BS
    pad = LIM + 12
    P = np.pad(prev, pad, mode='edge')
    ci = cur[:by * BS, :bx * BS].reshape(by, BS, bx, BS).transpose(0, 2, 1, 3)
    yy, xx = np.meshgrid(np.arange(by) * BS, np.arange(bx) * BS, indexing='ij')
    ox = np.clip(np.round(vec[..., 0]).astype(int), -LIM - 4, LIM + 4)
    oy = np.clip(np.round(vec[..., 1]).astype(int), -LIM - 4, LIM + 4)
    sy = (yy + oy + pad)[:, :, None, None] + np.arange(BS)[None, None, :, None]
    sx = (xx + ox + pad)[:, :, None, None] + np.arange(BS)[None, None, None, :]
    return np.abs(P[sy, sx] - ci).sum((2, 3))


def komsu(v, dy, dx):
    return np.pad(v, ((1, 1), (1, 1), (0, 0)), mode='edge')[1 + dy:1 + dy + v.shape[0], 1 + dx:1 + dx + v.shape[1]]


def blok_akis_ince(cur, prev, tahmin=None):
    """Blok eşleştirme: üç katlı ışıklılık piramidi, her katta yerel SAD araması, sıfır ve komşu blok adaylarıyla
    yayılım, son katta alt piksel parabolü. Döner: blok akışı (by,bx,2), blok dokusu (std), son SAD.
    tahmin: piksel başına ön tahmin (H, W, 2), örneğin önceki karenin kamera modeli; arama onun çevresinde başlar."""
    pir_c, pir_p = [cur], [prev]
    for _ in range(2):
        pir_c.append(kucult(pir_c[-1]))
        pir_p.append(kucult(pir_p[-1]))
    akis = None
    for k in (2, 1, 0):
        c, p = pir_c[k], pir_p[k]
        by, bx = c.shape[0] // BS, c.shape[1] // BS
        if akis is None:
            if tahmin is None:
                ilk = np.zeros((by, bx, 2))
            else:
                s4 = BS * 4
                ilk = tahmin[s4 // 2::s4, s4 // 2::s4][:by, :bx] / 4
                ilk = np.pad(ilk, ((0, by - ilk.shape[0]), (0, bx - ilk.shape[1]), (0, 0)), mode='edge')
                ilk = np.where(np.isfinite(ilk), ilk, 0.0)
            r = 8
        else:
            up = np.repeat(np.repeat(akis, 2, 0), 2, 1) * 2
            up = np.pad(up, ((0, max(0, by - up.shape[0])), (0, max(0, bx - up.shape[1])), (0, 0)), mode='edge')
            ilk, r = up[:by, :bx], 2
        akis, sad, _ = blok_ara(c, p, BS, ilk, r)
        for _ in range(2):   # aday yayılımı
            adaylar = [np.zeros_like(akis)] + [komsu(akis, dy, dx) for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1))]
            for a_ in adaylar:
                sa = sad_at(c, p, a_)
                daha = sa < sad
                sad = np.where(daha, sa, sad)
                akis = np.where(daha[..., None], np.round(a_), akis)
    ince = akis.copy()
    for eksen in (0, 1):
        e = np.zeros(2); e[eksen] = 1
        mm, mp = sad_at(cur, prev, akis - e), sad_at(cur, prev, akis + e)
        payda = mm - 2 * sad + mp
        dlt = np.where(payda > 0, 0.5 * (mm - mp) / np.where(payda > 0, payda, 1), 0.0)
        ince[..., eksen] = akis[..., eksen] + np.clip(dlt, -0.5, 0.5)
    by, bx = akis.shape[:2]
    doku = cur[:by * BS, :bx * BS].reshape(by, BS, bx, BS).std((1, 3))
    return ince, doku, sad


def kuresel_kayma(cur, prev, r=12):
    """Bütün karenin tek bir kayması, 1/8 çözünürlükte kaba arama (±r, tam çözünürlükte ±8r piksel).
    Önceki kamera modeli yokken (ilk kare, sahne kesmesinden sonra) hızlı dönüşü yakalamak için."""
    c, p = cur, prev
    for _ in range(3):
        c, p = kucult(c), kucult(p)
    h, w = c.shape
    P = np.pad(p, r, mode='edge')
    en, en_k = np.inf, (0, 0)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            e = np.abs(P[r + dy:r + dy + h, r + dx:r + dx + w] - c)[r:-r, r:-r].mean()
            if e < en:
                en, en_k = e, (dx, dy)
    return np.broadcast_to(np.array(en_k, float) * 8, (H, W, 2)).copy()


def piksele(blok):
    return np.repeat(np.repeat(blok, BS, 0), BS, 1)[:H, :W]


# ---------------------------------------------------------------- kamera modeli

def rodrigues(w):
    th = np.linalg.norm(w)
    if th < 1e-12:
        return np.eye(3)
    k = w / th
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K


def kamera_akisi(th, u, v, d):
    """th = [w(3), t(3), log f, phi]. u, v piksel konumu, d derinlik tamponu değeri.
    Ters derinlik, ölçek dışında, tamponun doğrusal bir fonksiyonu: cos(phi) - sin(phi) d. Ölçek ötelemeye katılır.
    phi = 45 derece klasik D3D derinliği (1 - d), -90 derece ters Z (d) verir; ikisinin arası da kapsanır."""
    w, t, f, phi = th[0:3], th[3:6], math.exp(th[6]), th[7]
    x = (u + 0.5 - W / 2) / f
    y = -(v + 0.5 - H / 2) / f
    inv = np.maximum(math.cos(phi) - math.sin(phi) * d, 1e-6)
    X = np.stack([x / inv, y / inv, 1.0 / inv], -1)
    R = rodrigues(w)
    Xp = X @ R.T + t
    up = f * Xp[..., 0] / Xp[..., 2] + W / 2 - 0.5
    vp = -f * Xp[..., 1] / Xp[..., 2] + H / 2 - 0.5
    return np.stack([up - u, vp - v], -1)


def odak_piksel(genislik, fov):
    """Convert a horizontal field of view in degrees to pixels."""
    if not 0.0 < fov < 180.0:
        raise ValueError("Horizontal FOV must be between 0 and 180 degrees")
    tan = math.tan(math.radians(fov) / 2)
    if not tan or not math.isfinite(genislik / (2 * tan)):
        raise ValueError("Invalid focal length")
    return genislik / (2 * tan)


def gn(th, u, v, d, obs, iters=12, f0=None, lam=1e-3, sabit=False):
    th = th.copy()
    # Never solve for a DOF that the camera cannot use. Zeroing translation
    # after the solve lets it absorb rotation in the normal equations.
    if DERINLIKSIZ:
        th[3:6] = 0.0
    active = [0, 1, 2] if DERINLIKSIZ else [0, 1, 2, 3, 4, 5, 7]
    if not sabit:
        active.append(6)
    # Leave room for the finite-difference perturbation before exp(log f).
    log_limit = math.log(np.finfo(float).max) - 1.0
    for step in range(iters + 1):
        if (not np.isfinite(th).all() or abs(th[6]) >= log_limit
                or not np.isfinite(np.linalg.norm(th[:3]))):
            return None
        if step == iters:
            return th
        r = (kamera_akisi(th, u, v, d) - obs).reshape(-1)
        J = np.empty((r.size, len(active)))
        for col, j in enumerate(active):
            e = np.zeros_like(th)
            e[j] = 1e-5
            J[:, col] = ((kamera_akisi(th + e, u, v, d) - obs).reshape(-1) - r) / 1e-5
        ok = np.isfinite(r) & np.isfinite(J).all(1)
        r, J = r[ok], J[ok]
        if r.size < len(active):
            return None
        A = J.T @ J + lam * np.eye(len(active))
        g = J.T @ r
        if not sabit and f0 is not None:
            A[-1, -1] += 50.0
            g[-1] += 50.0 * (th[6] - f0)
        if not np.isfinite(A).all() or not np.isfinite(g).all():
            return None
        try:
            adim = np.linalg.solve(A, g)
        except np.linalg.LinAlgError:
            return None
        if not np.isfinite(adim).all():
            return None
        th[active] -= adim
        th[7] = float(np.clip(th[7], -math.pi / 2 - 0.3, math.pi / 4 + 0.3))


def kamera_kestir(blok, doku, d_blok, rng, f_tahmin, sabit=False):
    by, bx = blok.shape[:2]
    vv, uu = np.meshgrid(np.arange(by) * BS + BS / 2 - 0.5, np.arange(bx) * BS + BS / 2 - 0.5, indexing='ij')
    sec = (doku > 0.01) & np.isfinite(d_blok) & (d_blok < 0.99999) & np.isfinite(blok).all(-1)
    u, v, d, o = uu[sec], vv[sec], d_blok[sec], blok[sec]
    if u.size < 30 or not math.isfinite(f_tahmin) or f_tahmin <= 0:
        return None, 0.0
    f0 = math.log(f_tahmin)
    en_iyi, en_iyi_n = None, -1
    for deneme in range(60):
        i = rng.choice(u.size, 12, replace=False)
        phi0 = math.pi / 4 if deneme % 2 == 0 else -math.pi / 2   # klasik ve ters Z, sırayla
        th = gn(np.array([0, 0, 0, 0, 0, 0, f0, phi0]), u[i], v[i], d[i], o[i], iters=8, f0=f0, sabit=sabit)
        if th is None:
            continue
        e = np.linalg.norm(kamera_akisi(th, u, v, d) - o, axis=-1)
        n = int((np.nan_to_num(e, nan=1e9) < 2.0).sum())
        if n > en_iyi_n:
            en_iyi, en_iyi_n = th, n
    if en_iyi is None:
        return None, 0.0
    e = np.linalg.norm(kamera_akisi(en_iyi, u, v, d) - o, axis=-1)
    ic = np.nan_to_num(e, nan=1e9) < 2.0
    if ic.sum() < 12:
        return None, 0.0
    th = gn(en_iyi, u[ic], v[ic], d[ic], o[ic], iters=10, f0=f0, sabit=sabit)
    return (th, float(ic.mean())) if th is not None else (None, 0.0)


def bukul(prev, akis):
    """prev'i akışla şimdiki kareye taşır (çift doğrusal örnekleme)."""
    uu, vv = np.meshgrid(np.arange(W, dtype=float), np.arange(H, dtype=float))
    x = np.clip(uu + akis[..., 0], 0, W - 1.001)
    y = np.clip(vv + akis[..., 1], 0, H - 1.001)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    p = prev
    return (p[y0, x0] * (1 - fx) * (1 - fy) + p[y0, x0 + 1] * fx * (1 - fy)
            + p[y0 + 1, x0] * (1 - fx) * fy + p[y0 + 1, x0 + 1] * fx * fy)


def blok_hata(cur, prev, akis):
    e = np.abs(cur - bukul(prev, np.where(np.isfinite(akis), akis, 0.0)))
    by, bx = H // BS, W // BS
    return e[:by * BS, :bx * BS].reshape(by, BS, bx, BS).mean((1, 3))


def kamera_kalinti(blok, cur, prev, dbuf, th):
    """Piksel başına: blok başına kamera hareketi ile blok hareketinden görüntüyü daha iyi açıklayanı seçer.
    Kamera seçilen blokta hareket derinlikten piksel başına hesaplanır (nesne kenarları keskin kalır)."""
    bp = piksele(blok)
    if th is None:
        return bp, np.zeros((H, W), bool), None
    uu, vv = np.meshgrid(np.arange(W, dtype=float), np.arange(H, dtype=float))
    kam = kamera_akisi(th, uu, vv, dbuf)
    kam = np.where(np.isfinite(kam), kam, bp)
    ek = blok_hata(cur, prev, kam)
    eb = blok_hata(cur, prev, bp)
    # Kamera varsayılan; blok hareketi ancak görüntüyü açıkça daha iyi açıklıyorsa (hareketli nesne, HUD) seçilir.
    # SAD'ı en aza indiren blok, tekrarlayan dokuda yanlış kaymayla da düşük hata verebilir; bu yüzden eşik sert.
    sec = ~(eb < ek * 0.7 - 0.005)
    up = piksele(sec)
    return np.where(up[..., None], kam, bp), up, kam


def kare_akisi(cur, prev, dbuf, onceki, rng, ilk_odak, *, sabit=False, yakin_esik=None):
    """Estimate one pair. The caller owns history and resets it on a failed fit."""
    if cur.shape != (H, W) or prev.shape != cur.shape or dbuf.shape != cur.shape or H % BS or W % BS:
        raise ValueError("Expected matching images aligned to the block size")
    blok, doku, sad = blok_akis_ince(cur, prev)
    bp = piksele(blok)
    if GUDUMLU:
        if onceki is not None:
            v, u = np.indices(cur.shape, dtype=float)
            aday, _, maliyet = blok_akis_ince(cur, prev, tahmin=kamera_akisi(onceki, u, v, dbuf))
            blok = np.where((maliyet < sad)[..., None], aday, blok)
            sad = np.minimum(sad, maliyet)
        # The previous camera can be stationary immediately before a reversal.
        # Compete against BOTH previous costs. A tie keeps the first candidate.
        aday, _, maliyet = blok_akis_ince(cur, prev, tahmin=kuresel_kayma(cur, prev))
        blok = np.where((maliyet < sad)[..., None], aday, blok)
    merkez = dbuf[BS // 2::BS, BS // 2::BS]
    if yakin_esik is not None:
        doku = np.where(merkez < yakin_esik, 0.0, doku)
    odak = ilk_odak if sabit or onceki is None else math.exp(onceki[6])
    th, oran = kamera_kestir(blok, doku, merkez, rng, odak, sabit=sabit)
    kk, sec, _ = kamera_kalinti(blok, cur, prev, dbuf, th)
    if yakin_esik is not None:
        yakin = dbuf < yakin_esik
        kk = np.where(yakin[..., None], piksele(blok), kk)
        sec &= ~yakin
    return bp, kk, sec, th, oran


# ---------------------------------------------------------------- senaryolar

def yol(ad, n):
    """Kamera yolu: her kare için (konum, kameradan dünyaya dönme)."""
    out = []
    for t in range(n):
        if ad == 'yavas_donus':
            C, R = np.array([0, 1.6, -4.0]), rot(math.radians(1.5 * t), math.radians(-5))
        elif ad == 'hizli_donus':
            C, R = np.array([0, 1.6, -4.0]), rot(math.radians(6.0 * t), math.radians(-5 + 1.0 * t))
        elif ad == 'ileri_yuru':
            C, R = np.array([0.05 * t, 1.6, -6.0 + 0.15 * t]), rot(math.radians(3), math.radians(-6))
        elif ad == 'duz_duvar':
            C, R = np.array([0.08 * t, 1.6, -4.0]), rot(math.radians(-10 + 1.2 * t), math.radians(-4))
        else:  # hareketli nesne, HUD, gürültü: yavaş dönüş + yürüyüş
            C, R = np.array([0.03 * t, 1.6, -5.0 + 0.05 * t]), rot(math.radians(2.0 * t), math.radians(-6))
        out.append((C.astype(float), R))
    return out


SENARYOLAR = {
    'yavas_donus': dict(sahne=lambda: oda()),
    'hizli_donus': dict(sahne=lambda: oda()),
    'ileri_yuru': dict(sahne=lambda: oda()),
    'hareketli_nesne': dict(sahne=lambda: oda(hareketli=(8, (0.25, 0, 0)))),
    'duz_duvar': dict(sahne=lambda: oda(desen='duz')),
    'hud': dict(sahne=lambda: oda(), hud=True),
    'gurultu': dict(sahne=lambda: oda(hareketli=(8, (0.25, 0, 0))), gurultu=0.02),
    'ters_z': dict(sahne=lambda: oda(hareketli=(8, (0.25, 0, 0))), ters_z=True),
}


def hud_maske():
    m = np.zeros((H, W), bool)
    m[H - 34:H - 10, 16:176] = True       # alt sol çubuk
    m[12:40, W - 140:W - 16] = True        # üst sağ sayaç
    m[H // 2 - 2:H // 2 + 2, W // 2 - 14:W // 2 + 14] = True   # nişangah
    m[H // 2 - 14:H // 2 + 14, W // 2 - 2:W // 2 + 2] = True
    return m


def istatistik(e):
    if e.size == 0:
        return None
    return dict(n=int(e.size), ort=float(e.mean()), medyan=float(np.median(e)), p95=float(np.percentile(e, 95)),
                ust1=float((e > 1).mean()), ust3=float((e > 3).mean()))


def calistir(ad, kare=10, tohum=1, fov=None):
    cfg = SENARYOLAR[ad]
    sahne = cfg['sahne']()
    rng = np.random.default_rng(tohum)
    pozlar = yol(ad, kare + 1)
    hud = hud_maske() if cfg.get('hud') else None
    kareler = []
    for t in range(kare + 1):
        lum, z, X, oid = ciz(sahne, t, pozlar[t])
        if hud is not None:
            yy, xx = np.mgrid[0:H, 0:W]
            yazi = 0.95 - 0.5 * (((xx // 3) + (yy // 4)) % 2) * ((xx // 9) % 3 != 0)   # yazıya benzer desen
            lum = np.where(hud, yazi, lum).astype(np.float32)
        if cfg.get('gurultu'):
            lum = lum + rng.normal(0, cfg['gurultu'], lum.shape).astype(np.float32)
        kareler.append((lum, z, X, oid))
    toplam = {k: {'blok': [], 'kamera': []} for k in ('hepsi', 'sabit', 'hareketli', 'hud', 'acik')}
    f_hata, oranlar, secimler = [], [], []
    onceki_th = None
    ilk_odak = odak_piksel(W, fov) if fov is not None else F_TRUE * 1.15
    for t in range(1, kare + 1):
        lum, z, X, oid = kareler[t]
        lum_o, z_o = kareler[t - 1][0], kareler[t - 1][1]
        gt, gecerli = gercek_hareket(sahne, t, pozlar[t], pozlar[t - 1], X, oid, z_o)
        if hud is not None:
            gt = np.where(hud[..., None], 0.0, gt)
            gecerli = gecerli | hud
        dbuf = derinlik_tamponu(z, cfg.get('ters_z', False))
        if DERINLIKSIZ:
            dbuf = np.full_like(dbuf, 0.5)   # derinlik yok: her piksel aynı; öteleme sıfır tutulduğu için değeri önemsiz
        bp, kk, secim, onceki_th, oran = kare_akisi(
            lum, lum_o, dbuf, onceki_th, rng, ilk_odak, sabit=fov is not None)
        secimler.append(float(secim.mean()))
        if onceki_th is not None:
            f_hata.append(abs(math.exp(onceki_th[6]) / F_TRUE - 1))
        oranlar.append(oran)
        hareketli = (oid == sahne.hareketli[0]) if sahne.hareketli else np.zeros_like(gecerli)
        hm = hud if hud is not None else np.zeros_like(gecerli)
        bolge = {
            'hepsi': gecerli,
            'sabit': gecerli & ~hareketli & ~hm,
            'hareketli': gecerli & hareketli,
            'hud': hm,
            'acik': ~gecerli & np.isfinite(gt).all(-1),
        }
        for k, m in bolge.items():
            if m.any():
                for ad_y, est in (('blok', bp), ('kamera', kk)):
                    toplam[k][ad_y].append(np.linalg.norm(est[m] - gt[m], axis=-1))
    sonuc = {k: {y: istatistik(np.concatenate(v)) if v else None for y, v in d.items()} for k, d in toplam.items()}
    sonuc['_kamera'] = dict(uyum_orani_ort=float(np.mean(oranlar)), kamera_secilen=float(np.mean(secimler)),
                            odak_hatasi_ort=float(np.mean(f_hata)) if f_hata else None)
    return sonuc


def main():
    global DERINLIKSIZ
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenes", nargs="*")
    parser.add_argument("--derinliksiz", action="store_true")
    parser.add_argument("--fov", type=float, help="Fixed horizontal FOV in degrees")
    parser.add_argument("--output", help="Output JSON file")
    args = parser.parse_args()
    DERINLIKSIZ = args.derinliksiz
    tum = {}
    for ad in args.scenes or SENARYOLAR:
        if ad not in SENARYOLAR:
            parser.error("Unknown scene: " + ad)
        r = calistir(ad, fov=args.fov)
        tum[ad] = r
        h = r['hepsi']
        print(f"{ad:16s} blok ort {h['blok']['ort']:.2f} p95 {h['blok']['p95']:.2f} | "
              f"kamera ort {h['kamera']['ort']:.2f} p95 {h['kamera']['p95']:.2f} | "
              f"uyum {r['_kamera']['uyum_orani_ort']:.2f} odak hatası {r['_kamera']['odak_hatasi_ort']}", flush=True)
    name = args.output or ('sonuclar-derinliksiz.json' if DERINLIKSIZ else 'sonuclar.json')
    with open(name, 'w', encoding='utf-8') as out:
        json.dump(tum, out, indent=1, ensure_ascii=False, allow_nan=False)


if __name__ == '__main__':
    main()
