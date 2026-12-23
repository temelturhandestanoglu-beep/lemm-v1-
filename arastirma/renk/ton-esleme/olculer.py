"""Ölçüler. f oyunun karesi, a NR'nin kaydırıcısız cevabı, o çıktı; (h, w, 3) float32, 0..255. Sınırlar SINAV.md'de."""
import numpy as np
import cv2

LU = np.array([.2126, .7152, .0722], 'f4')
M1 = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566],
               [.0883024619, .2817188376, .6299787005]], 'f4')
M2 = np.array([[.2104542553, .7936177850, -.0040720468], [1.9779984951, -2.4285922050, .4505937099],
               [.0259040371, .7827717662, -.8086757660]], 'f4')
SG = [0, 1, 2, 4, 8, 16, 32]      # ölçek sınırları (piksel, Gauss sapması): altı bant


def G(x, s):
    return cv2.GaussianBlur(x, (0, 0), s, borderType=cv2.BORDER_REFLECT)


def lab(c):
    c = np.clip(c / 255., 0, 1)
    c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4).astype('f4')
    return (np.cbrt(np.maximum(c @ M1.T, 0)) @ M2.T).astype('f4')


def kenar(f):
    """güçlü kenar çevresi: 5x5'te parlaklık aralığı 40 kodun üstünde, 4 piksel genişletilmiş"""
    y = f @ LU
    r = cv2.dilate(y, np.ones((5, 5))) - cv2.erode(y, np.ones((5, 5)))
    return cv2.dilate((r > 40).astype('u1'), np.ones((9, 9))) > 0


def ayrinti(a, o, S=np.s_[:, :]):
    """NR ayrıntısının kalan payı, altı ölçekte, YERİNDE: çıktının o ölçekteki deseni NR'nin deseninin ne kadarını taşıyor.
    Her yerde 1'de kesilir, yani bir yerdeki artış başka yerdeki kaybı kapatamaz. 1,000 = hiç kayıp yok."""
    B = []
    for x in (a, o):
        y = x @ LU
        z = [y] + [G(y, s) for s in SG[1:]]
        B.append([z[i] - z[i + 1] for i in range(6)])
    pay, yitik = [], []
    for i in range(6):
        g = 1.5 * SG[i + 1] + 2
        aa, oa = G(B[0][i] ** 2, g), G(B[0][i] * B[1][i], g)
        E = np.sqrt(np.maximum(aa, 0))
        p, w = np.minimum(oa / (aa + 1e-6), 1.), E * (E > .35)
        pay.append(float((w * p)[S].sum() / (w[S].sum() + 1e-9)))
        yitik.append(float(((p < .9) & (E > 1.))[S].mean() * 100))
    return pay, max(yitik[:4])


def tek(f, a, o, m=12):
    f, a, o = [x.astype('f4') for x in (f, a, o)]
    S, r, e, d = np.s_[m:-m, m:-m], {}, a - f, o - f
    y, ge, gd = (f @ LU)[S], G(e, 12)[S], G(d, 12)[S]
    # geniş ton ve renk: 12 piksellik ortalamada oyundan uzaklık (parlaklık; en kötü kanal)
    r['ton_nr'], r['ton'] = float(np.abs(ge @ LU).mean()), float(np.abs(gd @ LU).mean())
    q, w = np.abs(gd).max(-1), np.abs(ge).max(-1)
    r['renk_nr'], r['renk'] = float(w.mean()), float(q.mean())
    r['tonkotu4'], r['tonkotu10'] = float((q > w + 4).mean() * 100), float((q > w + 10).mean() * 100)
    for k, b in (('koyu', y <= 32), ('orta', (y > 32) & (y < 192)), ('parlak', y >= 192)):
        var = b.sum() > 400
        r[k + '_nr'] = float((e[S] @ LU)[b].mean()) if var else np.nan
        r[k] = float((d[S] @ LU)[b].mean()) if var else np.nan
    F, A, O = lab(f[S]), lab(a[S]), lab(o[S])
    r['dE_nr'], r['dE'] = float(np.linalg.norm(A - F, axis=-1).mean()), float(np.linalg.norm(O - F, axis=-1).mean())
    c = lambda x: float(np.hypot(x[..., 1], x[..., 2]).mean())
    r['doygunluk_nr'], r['doygunluk'] = c(A) / c(F), c(O) / c(F)
    r['ayrinti'], r['yitik'] = ayrinti(a, o, S)
    # kenar çevresi: 2 piksellik ortalamada oyundan uzaklığı NR'ninkini aşan pay (hale, renk taşması)
    K = kenar(f)[S]
    x = np.abs(G(d, 2)[S]).max(-1) - np.abs(G(e, 2)[S]).max(-1)
    r['hale3'], r['hale8'] = [float((x[K] > t).mean() * 100) if K.any() else 0. for t in (3, 8)]
    r['ezik'] = float((((o[S] @ LU) < 1) & (y >= 4)).mean() * 100)      # oyunda siyah değilken siyaha yapışan
    return r


def titreme(f, a, o, vx, vy):
    """art arda kareler, kaymayla hizalı: (o - f) ile (a - f) kareden kareye ne kadar oynuyor (kod)"""
    n, m = [], []
    for t in range(1, len(f)):
        h, w = f[t].shape[:2]
        M = np.float32([[1, 0, vx], [0, 1, vy]])
        k = lambda x: cv2.warpAffine(x.astype('f4'), M, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
        E = lambda x: G((x[t].astype('f4') - f[t]) - k(x[t - 1].astype('f4') - f[t - 1].astype('f4')), 1.5)[16:-16, 16:-16]
        n.append(np.abs(E(a) @ LU).mean())
        m.append(np.abs(E(o) @ LU).mean())
    return float(np.mean(n)), float(np.mean(m))


def pompalanma(kare, onceki, mv):
    """hareketli nesneli sahne: kare = (f, a, o). Yalnız iki karede de aynı yüzeyin göründüğü yer.
    Döner: ince (1,5 piksel) ve geniş (12 piksel) ölçekte NR'nin ve çıktının oynaması (kod)"""
    h, w = kare[0].shape[:2]
    yy, xx = np.mgrid[:h, :w].astype('f4')
    X, Y = xx + mv[..., 0], yy + mv[..., 1]
    k = lambda z: cv2.remap(z, X, Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    f, a, o = [x.astype('f4') for x in kare]
    F, A, O = [x.astype('f4') for x in onceki]
    ok = (X > 8) & (X < w - 9) & (Y > 8) & (Y < h - 9) & (np.abs(k(F) - f).max(-1) < 6)
    ok = cv2.erode(ok.astype('u1'), np.ones((5, 5))) > 0
    r = []
    for s in (1.5, 12):
        W = G(ok.astype('f4'), s) + 1e-3
        r += [float(np.abs(G((((x - f) @ LU) - k((P - F) @ LU)) * ok, s) / W)[ok].mean()) for x, P in ((a, A), (o, O))]
    return r
