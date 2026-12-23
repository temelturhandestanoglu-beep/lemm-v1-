"""Ton ve renk eşleme, 2.1.17 sonrası aday: sayısal karşılık (referans). Ürüne yazılırsa gölgelendirici bununla karşılaştırılır.

Yöntem tek cümlede: NR'nin bir renge o bölgede ORTALAMA ne yaptığını ölçer ve yalnız onu geri alır. Düzeltme oyunun kendi
yüzey renginin fonksiyonudur; NR'nin o ortalamadan ayrılan her şeyi (doku, çizgi, küçük gölge) olduğu gibi kalır.

Durumsuzdur: önceki kareden hiçbir şey okumaz. Sıra, ekran kartının adımlarıyla aynıdır:
  1 çeyrek ölçü   oyun (f), NR (a) 4x4 ortalamaları; oyunun kare toplamı; ikisinin en büyük kanal farkı
  2 yüzey         z = M + alfa*(f - M) (yönlendirilmiş süzgeç): dokuda çevre ortalaması M, güçlü kenarda pikselin kendisi
  3 toplamlar     64 piksellik bölge x 10 parlaklık kovası; f - a'nın yüzey rengine göre doğrusal bağı
  4 çözüm         komşu bölgelerle 1-2-1, az örnekte bütün resmin bağına yaslanır
  5 uygulama      piksel başına üç yönde doğrusal okuma, karşıtlık kuralı ve sınırlar

Karşıtlık kuralı: düzeltmenin bir yüzey içinde değişen payı NR'nin yerel karşıtlığını artırıyorsa alınır, azaltıyorsa atılır.
NR'nin keskinleştirdiği doku ve yazı bu yüzden hiçbir zaman yumuşatılmaz; geniş ton yine de yerine gelir.

f, a: (h, w, 3) float32, 0..255 (görüntü kodu). s: kaydırıcı, 0..1. 0'da çıktı a'nın kendisidir.
"""
import numpy as np

LUMA = np.array([.2126, .7152, .0722], 'f4')
CEYREK, YARICAP, BOLGE, KOVA = 4, 7, 64, 10      # piksel, çeyrek hücre, piksel, adet
KENAR = 40.       # kod: bu sapmanın üstündeki çevre doku değil yüzey sınırıdır
KOVA_USSU = .6    # koyu tonlara daha ince kova
YAS_SABIT, YAS_RENK = 60., .6    # bölgenin bütün resme yaslanması (örnek sayısı; renk eğiminde payı)
BUT_SABIT, BUT_RENK = 8., .08
KAT = 1.5         # düzeltme, NR'nin o çevrede gerçekten yaptığı değişikliğin bu katını geçmez
ASIM = 8.         # kod: yüzey, oyunun kendi seviyesini en çok bu kadar geçer
PAY = .7          # yüzey, oyun ile NR'nin koyu olanının bu katından koyu (açıkta: beyaza uzaklık) olmaz
YUMUSAK = 6.      # kod: karşıtlık kuralının iki yanı arasındaki geçiş
DIP = 6.          # kod: oyundaki piksel bundan açıksa, bunun altında çizgiler siyaha yapışmaz, sıkışır


def _pad(x, k):
    h, w = x.shape[:2]
    return np.pad(x, ((0, -h % k), (0, -w % k)) + ((0, 0),) * (x.ndim - 2), mode='edge')


def _kutu(x, k):
    h, w = x.shape[0] // k, x.shape[1] // k
    return x.reshape(h, k, w, k, -1).mean((1, 3), dtype='f8').astype('f4')


def _cadir(x, r=YARICAP):
    """(r+1-|i|) ağırlıklı iki yönlü ortalama, kenarda en yakın hücre."""
    q = np.arange(-r, r + 1)
    g = (r + 1 - np.abs(q)).astype('f4')
    g /= g.sum()
    for ax in (0, 1):
        n = x.shape[ax]
        x = sum(g[i] * np.take(x, np.clip(np.arange(n) + q[i], 0, n - 1), ax) for i in range(len(q)))
    return x


def _fp16(x, olcek=1.):
    return (x * olcek).astype('f2').astype('f4') / olcek


def _yer(p, n):
    p = np.clip(p, 0, n - 1)
    i = np.minimum(p.astype('i4'), max(n - 2, 0))
    return i, np.minimum(i + 1, n - 1), (p - i).astype('f4')


def _kova(y):
    return _yer(np.power(np.clip(y, 0, 255) / 255., KOVA_USSU) * (KOVA - 1), KOVA)


def _ozellik(c):
    y = c @ LUMA
    return y, np.stack([np.ones_like(y), (c[..., 0] - y) / 255., (c[..., 2] - y) / 255.], -1).astype('f4')


def yuzey(f, a):
    """1 ve 2: çeyrek ölçülü yüzey rengi Z, F - A, ve piksele büyütülecek altı kanal (M 3, alfa, NR'nin parlaklık ortalaması, değişiklik)."""
    p2 = _kutu(_pad(f, CEYREK), CEYREK // 2)
    A, F = _kutu(_pad(a, CEYREK), CEYREK), _kutu(p2, 2)
    # ikinci kuvvet 127,5 çevresinde saklanır: yarım duyarlıkta fark kaybolmasın
    K = _fp16(_kutu(((p2 - 127.5) ** 2).sum(-1)[..., None], 2)[..., 0], 1 / 65025.)
    F, A = _fp16(F, 1 / 255.), _fp16(A, 1 / 255.)
    E = _fp16(np.abs(F - A).max(-1), 1 / 255.)
    M = _cadir(F)
    v = np.maximum(_cadir(K) - ((M - 127.5) ** 2).sum(-1), 0) / (3 * KENAR * KENAR)
    al = (v / (v + 1)).astype('f4')
    act, MA = _cadir(E), _cadir(A @ LUMA)
    Q = np.dstack([_fp16(M, 1 / 255.), _fp16(al), _fp16(MA, 1 / 255.), _fp16(act, 1 / 255.)])
    return Q[..., :3] + Q[..., 3:4] * (F - Q[..., :3]), F - A, Q


def toplamlar(Z, D):
    """3: (bölge y, bölge x, kova, 15): S'nin altı ayrı terimi (1 p q pp pq qq), T'nin dokuzu (1 p q) x (r g b)."""
    H, W = Z.shape[:2]
    t = BOLGE // CEYREK
    ty, tx = -(-H // t), -(-W // t)
    y, P = _ozellik(Z)
    b0, b1, bt = _kova(y)
    p, q = P[..., 1], P[..., 2]
    V = np.concatenate([np.stack([np.ones_like(p), p, q, p * p, p * q, q * q], -1),
                        (P[..., :, None] * D[..., None, :]).reshape(H, W, 9)], -1).reshape(-1, 15)
    gy, gx = np.mgrid[:H, :W]
    i0 = (gy // t) * tx + gx // t
    out = np.zeros((ty * tx * KOVA, 15))
    for b, g in ((b0, 1 - bt), (b1, bt)):
        i, g = (i0 * KOVA + b).ravel(), g.ravel()
        for k in range(15):
            out[:, k] += np.bincount(i, g * V[:, k], out.shape[0])
    return out.reshape(ty, tx, KOVA, 15)


def _121(M, ax):
    """komşu + 2 x kendisi + komşu, yarısı; dışarıda komşu yoktur."""
    n = M.shape[ax]
    z = np.zeros_like(np.take(M, [0], ax))
    p = np.concatenate([z, M, z], ax)
    s = lambda i: np.take(p, np.arange(i, i + n), ax)
    return .5 * s(0) + s(1) + .5 * s(2)


def _coz(M, B0, l0, l1):
    s = M[..., :6]
    S = np.stack([s[..., 0], s[..., 1], s[..., 2], s[..., 1], s[..., 3], s[..., 4], s[..., 2], s[..., 4], s[..., 5]], -1)
    S = S.reshape(M.shape[:-1] + (3, 3))
    L = np.diag([l0, l1, l1])
    return np.linalg.solve(S + L, M[..., 6:].reshape(M.shape[:-1] + (3, 3)) + L @ B0)


def cozum(M):
    """4: (bölge y, bölge x, kova, 3 özellik, 3 kanal)."""
    G = _121(M.sum((0, 1)), 0)
    t = G.sum(0)
    B0 = np.zeros((3, 3))
    B0[0] = t[6:9] / max(t[0], 1)
    BG = _coz(G / 2, np.broadcast_to(B0, (KOVA, 3, 3)), BUT_SABIT, BUT_RENK)
    return _coz(_121(_121(M, 0), 1) / 4, BG, YAS_SABIT, YAS_RENK)


def buyut(Q, h, w):
    yy, xx = np.mgrid[:h, :w].astype('f4')
    y0, y1, ty = _yer((yy + .5) / CEYREK - .5, Q.shape[0])
    x0, x1, tx = _yer((xx + .5) / CEYREK - .5, Q.shape[1])
    ty, tx = ty[..., None], tx[..., None]
    return (Q[y0, x0] * (1 - tx) + Q[y0, x1] * tx) * (1 - ty) + (Q[y1, x0] * (1 - tx) + Q[y1, x1] * tx) * ty


def dilim(B, z):
    h, w = z.shape[:2]
    y, P = _ozellik(z)
    yy, xx = np.mgrid[:h, :w].astype('f4')
    b = _kova(y)
    r = _yer((yy + .5) / BOLGE - .5, B.shape[0])
    c = _yer((xx + .5) / BOLGE - .5, B.shape[1])
    X, C = B.reshape(B.shape[:3] + (9,)).astype('f4'), np.zeros((h, w, 9), 'f4')
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                g = (r[2] if i else 1 - r[2]) * (c[2] if j else 1 - c[2]) * (b[2] if k else 1 - b[2])
                C += g[..., None] * X[r[i], c[j], b[k]]
    return np.einsum('hwi,hwij->hwj', P, C.reshape(h, w, 3, 3))


def duzeltme(f, a):
    f, a = np.asarray(f, 'f4'), np.asarray(a, 'f4')
    h, w = f.shape[:2]
    Z, D, Q = yuzey(f, a)
    B = cozum(toplamlar(Z, D))
    q = buyut(Q, h, w)
    M, al = q[..., :3], q[..., 3:4]
    z = M + al * (f - M)
    ay, zy = a @ LUMA, z @ LUMA
    an = q[..., 4] + q[..., 3] * (ay - q[..., 4])
    c = dilim(B, z)
    c = c * np.minimum(1, KAT * q[..., 5] / (np.abs(c).max(-1) + .01))[..., None]
    d = c @ LUMA
    # karşıtlık kuralı: d0 çevrenin ortak kayması, t yüzey içinde değişen pay
    d0 = np.clip(dilim(B, M) @ LUMA, -KAT * q[..., 5], KAT * q[..., 5])
    t = d - d0
    x = np.clip(.5 + .5 * (ay - q[..., 4]) * np.sign(t) / YUMUSAK, 0, 1)
    e = d0 + t * x * x * (3 - 2 * x)
    c, d = c + (e - d)[..., None], e
    g = zy - an
    e = np.clip(d, np.minimum(g, 0) - ASIM, np.maximum(g, 0) + ASIM)
    e = np.clip(e, np.minimum(PAY * np.minimum(zy, an) - an, 0),
                np.maximum((255 - an) - PAY * (255 - np.maximum(zy, an)), 0))
    x, t = ay + e, np.minimum(f @ LUMA, DIP)      # oyunun siyahı siyah kalır; oyunda siyah olmayan siyaha yapışmaz
    x = np.where(x < t, t * np.exp(np.minimum((x - t) / np.maximum(t, 1e-3), 0)), x)
    e = np.where(e < 0, np.minimum(x, ay) - ay, e)
    return c + (e - d)[..., None]


def esle(f, a, s=1.):
    """Kayan noktalı sonuç. Ekrana 8 (ya da 10) bite bir kez yuvarlanarak gider."""
    a = np.asarray(a, 'f4')
    return a if s <= 0 else np.clip(a + s * duzeltme(f, a), 0, 255)
