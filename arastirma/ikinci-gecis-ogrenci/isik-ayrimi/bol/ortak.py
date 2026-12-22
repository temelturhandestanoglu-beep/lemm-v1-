# SPDX-License-Identifier: GPL-3.0-or-later
"""Ortak Hızlı ekran yolu, 470134b9, il.comp, nr_renodx.cpp.

SDR, 2.00, ayar 2, dolgu açık, NR_IL_JUDGE kapalı, iki yuva,
hareket var, gerçek derinlik yok. Sıfırlama karesi dışarıda tutulur.
Yuva katkılarına, ağ geçmişine veya girdilere yazılmaz. Kaynak ve
katkılar [0,1] ölçeğinde, katkılar işaretli. Yazılımsal yaklaşım,
GPU ile bit eşitliği iddiası yok.
"""
import cv2
import numpy as np


def _s(a, b, x):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)


def repair_weight(fresh, old, T):
    def norm(u):
        return np.sqrt(np.sum(u*u, axis=-1))
    d = norm(old-fresh)
    r = d/(.006+np.maximum(norm(old), norm(fresh)))
    p = .65*_s(.012, .075, d)*_s(.3, 1.1, r)
    return np.maximum(1.-np.clip(T.reshape(d.shape), 0., 1.), p)[..., None]


def _bil(a, x, y):
    """Bilinear interpolation with edge clamping and no weight quantization."""
    h, w = a.shape[:2]
    xx, yy = np.floor(x), np.floor(y)
    fx, fy = (x-xx)[..., None], (y-yy)[..., None]
    i, j = xx.astype(np.int32), yy.astype(np.int32)
    l, r = i.clip(0,w-1), (i+1).clip(0,w-1)
    t, b = j.clip(0,h-1), (j+1).clip(0,h-1)
    return ((1.-fy)*((1.-fx)*a[t,l]+fx*a[t,r]) +
            fy*((1.-fx)*a[b,l]+fx*a[b,r]))


def _previous(prev, qx, qy):
    gh, gw = prev.shape[:2]
    valid = (qx>=0)&(qx<=gw)&(qy>=0)&(qy<=gh)
    cp = _bil(prev, qx-.5, qy-.5)
    ix, iy = np.floor(qx).astype(np.int32), np.floor(qy).astype(np.int32)
    # The optional last row and column serve q8 exactly on the inclusive edge.
    acc = np.zeros((gh+1, gw+1, 3), np.float32)
    cnt = np.zeros((gh+1, gw+1), np.float32)
    for y in range(-12, 13, 4):
        yo, yi, n = max(-y,0), max(y,0), min(gh-max(y,0), gh+1-max(-y,0))
        if n <= 0:
            continue
        for x in range(-12, 13, 4):
            xo, xi, m = max(-x,0), max(x,0), min(gw-max(x,0),gw+1-max(-x,0))
            if m <= 0:
                continue
            acc[yo:yo+n, xo:xo+m] += prev[yi:yi+n, xi:xi+m]
            cnt[yo:yo+n, xo:xo+m] += 1.
    mean = acc/np.maximum(cnt[...,None], 1.)
    cp[valid] -= mean[iy[valid], ix[valid]]
    cp[~valid] = 0.
    return cp


def _stable(old, fresh, mv, stay, prev):
    """il.comp STEP 6. Depth absent => age 1. n=2 => jump alpha cancels."""
    h, w = old.shape[:2]
    gh, gw = (h+7)//8, (w+7)//8
    sums = np.zeros((gh,gw,3), np.float32)
    still = np.zeros((gh,gw), np.float32)
    count = np.zeros_like(still)
    for y in (0,4):
        for x in range(8):
            s = stay[y::8,x::8]
            n, m = s.shape
            sums[:n,:m] += old[y::8,x::8]-fresh[y::8,x::8]
            still[:n,:m] += s > .5
            count[:n,:m] += 1.
    jump = (sums/count[...,None])*_s(.25,.75,count/16.)[...,None]
    by, bx = np.mgrid[0:gh,0:gw]
    by, bx = np.minimum(by*8+4,h-1), np.minimum(bx*8+4,w-1)
    motion = mv[by,bx]
    extent = np.array([w,h], np.float32)*2.
    ok = (np.abs(motion)<=extent).all(axis=-1)
    motion = np.where(ok[...,None], (1.-still/count)[...,None]*motion, -extent)
    if prev is not None:
        qx = (bx.astype(np.float32)+.5+motion[...,0])/8.
        qy = (by.astype(np.float32)+.5+motion[...,1])/8.
        jump += _previous(prev, qx, qy)
    vg = 1.-_s(.03,.08,np.hypot(motion[...,0],motion[...,1])/h)
    cn = .75*vg[...,None]*jump
    cn *= np.minimum(1.,.02/np.maximum(np.abs(cn).max(axis=-1,keepdims=True),1.e-6))
    # StableCur persists as RGBA16F between frames.
    return cn.astype(np.float16).astype(np.float32)


class Ortak:
    def __init__(self):
        self.prev = None

    def __call__(self, x, fresh, old, other, T, mv, stay, slot):
        x, fresh, old, other, T, mv, stay = [
            np.asarray(v, np.float32) for v in (x, fresh, old, other, T, mv, stay)]
        h, w = x.shape[:2]
        assert slot in (0,1) and mv.shape == (h,w,2)
        self.prev = _stable(old, fresh, mv, stay.reshape(h,w), self.prev)
        correction = cv2.resize(self.prev,(8*self.prev.shape[1],8*self.prev.shape[0]),
                                interpolation=cv2.INTER_LINEAR)[:h,:w]
        r = repair_weight(fresh, old, T)
        peak = np.max(np.abs(fresh),axis=-1,keepdims=True)
        prediction = fresh*(1.-.35*_s(.08,.28,peak))
        inferred = (1.-r)*other+r*prediction
        o = x+fresh+inferred if slot == 0 else x+inferred+fresh
        return np.clip(o+(1.-r)*correction, 0., 1.)
