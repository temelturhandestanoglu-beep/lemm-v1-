"""Offline experiments on F5 output. No depth, labels or correct motion are inputs."""
import ctypes
import math
from pathlib import Path

import numpy as np


class CameraFit:
    """Sparse rotation model. The native function sees 576 samples, not an image."""

    def __init__(self, library):
        self.lib = ctypes.CDLL(str(Path(library).resolve()))
        self.fit = self.lib.fit_camera
        self.fit.restype = ctypes.c_int
        self.fit.argtypes = [np.ctypeslib.ndpointer(np.float32, 2, flags='C_CONTIGUOUS'),
                             ctypes.c_int, ctypes.c_double, ctypes.c_double,
                             np.ctypeslib.ndpointer(np.float64, 1, flags='C_CONTIGUOUS')]

    @staticmethod
    def sample(flow):
        h, w, _ = flow.shape
        v, u = np.mgrid[:18, :32]
        u = ((u.ravel()+.5)*w/32).astype(int)
        v = ((v.ravel()+.5)*h/18).astype(int)
        return np.column_stack((u+.5-w/2, v+.5-h/2, flow[v, u])).astype('f')

    def solve(self, samples, w, focal):
        if samples.shape[1:] != (4,):
            raise ValueError('Expected (x, y, dx, dy) samples')
        out = np.zeros(11)
        if self.fit(samples, len(samples), w, focal, out):
            return out
        return None


def grid(h, w):
    v, u = np.indices((h, w), dtype=np.float32)
    return u, v


def project(model, xy):
    u, v = xy
    h, w = u.shape
    f = np.float32(model[9])
    r = model[:9].astype('f')
    x, y = (u+.5-w/2)/f, (v+.5-h/2)/f
    z = r[6]*x+r[7]*y+r[8]
    a = f*((r[0]*x+r[1]*y+r[2])/np.maximum(z, .1)-x)
    b = f*((r[3]*x+r[4]*y+r[5])/np.maximum(z, .1)-y)
    a[z < .1] = np.nan
    return np.stack((a, b), axis=-1)


def project_n3(th, xy):
    import n3_prototip as n
    # N3 uses y up. Convert both source and destination to y down.
    flip = np.diag([1., -1., 1.])
    r = flip @ n.rodrigues(th[:3]) @ flip
    return project(np.r_[r.ravel(), math.exp(th[6])], xy)


def box(a, r=2):
    # Rolling sums avoid long float32 prefix sums on native-size images.
    size = 2*r+1
    h, w = a.shape
    x = np.pad(a, ((0, 0), (r, r)), mode='edge')
    s = np.pad(sum(x[:, j:j+w] for j in range(size)), ((r, r), (0, 0)), mode='edge')
    return sum(s[j:j+h] for j in range(size)) / (size*size)


def sample_prev(prev, uv, flow):
    h, w = prev.shape
    x, y = uv[0]+flow[..., 0], uv[1]+flow[..., 1]
    valid = (x >= 0) & (x <= w-1) & (y >= 0) & (y <= h-1)
    x, y = np.where(valid, x, 0.), np.where(valid, y, 0.)
    i, j = np.minimum(x.astype(int), w-2), np.minimum(y.astype(int), h-2)
    a, b = x-i.astype('f'), y-j.astype('f')
    value = ((1-a)*prev[j, i] + a*prev[j, i+1])*(1-b) + ((1-a)*prev[j+1, i]+a*prev[j+1, i+1])*b
    return value, valid, (np.rint(y).astype(int), np.rint(x).astype(int))


def decide(prev, cur, xy, f5, camera, support, previous):
    """One causal choice per pixel. Never blend two motion vectors.

    Return pointwise, conservative and hysteretic votes plus an out-of-bounds rescue.
    Hysteresis transports the previous choice with the camera candidate and
    relaxes the threshold only while that candidate is still a better match.
    """
    empty = np.zeros(cur.shape, bool)
    if camera is None or not np.isfinite(support):
        return empty, empty, empty, empty
    a, va, _ = sample_prev(prev, xy, f5)
    b, vb, at = sample_prev(prev, xy, camera)
    valid = va & vb
    da, db = np.abs(a-cur), np.abs(b-cur)
    point = valid & (db < da)
    if support < .55:
        return point, empty, empty, empty
    # Require a textured, observable 5x5 neighbourhood. Costs are 8-bit levels.
    ef, ec = box(da * valid), box(db * valid)
    variance = box(cur*cur)-box(cur)**2
    margin = ef-ec
    confident = valid & (box(valid.astype('f')) == 1) & (variance > 9)
    confident &= (ec < 12) & (db <= da + 1) & (box(point.astype('f')) > .56)
    # Protect stationary opaque overlays even when their surroundings move.
    stationary = (np.max(np.abs(f5), axis=-1) < .75) & (np.abs(cur-prev) < 1)
    confident &= ~stationary
    enter = confident & (margin > 1.5) & (ec < .75*ef)
    keep = confident & previous[at] & (margin > .6) & (ec < .90*ef)
    # Separate ablation. F5 points off-screen, so its sampled colour is meaningless.
    # Accept only a valid textured camera match. Do not feed this vote into history.
    rescue = ~va & (box(vb.astype('f')) == 1) & (variance > 9)
    rescue &= (db < 20) & (box(db) < 12) & (box((db < 12).astype('f')) > .56)
    return point, enter, enter | keep, rescue


def ransac_camera(flow, rng, focal):
    """Fit the existing N3 solver directly to current F5 vectors, without any block search."""
    import n3_prototip as n
    n.H, n.W = flow.shape[:2]
    n.DERINLIKSIZ = True
    # Four central samples at each block centre. Include still points as valid measurements.
    centre = np.median(np.stack([flow[y::8, x::8] for y in (3, 4) for x in (3, 4)]), axis=0)
    weights = np.ones(centre.shape[:2])
    return n.kamera_kestir(centre, weights, .5*weights, rng, focal)


def n3_images(images, seed):
    """Only this control uses N3's wide multilevel image search."""
    import n3_prototip as n
    n.H, n.W = images.shape[1:]
    n.DERINLIKSIZ = True
    history = None
    rng = np.random.default_rng(seed)
    blank = np.full((n.H, n.W), .5)
    first = n.odak_piksel(n.W, 70)*1.15
    prev = images[0].astype('f')/255
    for im in images[1:]:
        cur = im.astype('f')/255
        _, vec, _, history, ratio = n.kare_akisi(cur, prev, blank, history, rng, first)
        yield vec, history, ratio
        prev = cur


def candidates(images, fields, library, seed=1, reference=None):
    """Sequential estimators. No access to the next frame, evaluation masks or depths."""
    import n3_prototip as n
    h, w = images.shape[1:]
    xy = grid(h, w)
    start = n.odak_piksel(w, 70)*1.15
    focal = {'sparse': start, 'ransac': start}
    rng = np.random.default_rng(seed)
    reference = iter(reference if reference is not None else n3_images(images, seed))
    memory = {k: np.zeros((h, w), bool) for k in ('sparse', 'ransac', 'search')}
    for t in range(1, len(images)):
        cur, prev = images[t].astype('f'), images[t-1].astype('f')
        f5 = fields[t].astype('f')
        raw_n3, image_fit, image_support = next(reference)
        direct = library.solve(library.sample(f5), w, focal['sparse'])
        robust, ratio = ransac_camera(f5, rng, focal['ransac'])
        focal['sparse'] = start if direct is None else direct[9]
        focal['ransac'] = start if robust is None else math.exp(robust[6])
        models = [('sparse', None if direct is None else project(direct, xy), 0. if direct is None else direct[10]),
                  ('ransac', None if robust is None else project_n3(robust, xy), ratio),
                  ('search', None if image_fit is None else project_n3(image_fit, xy), image_support)]
        outputs = {'F5': f5, 'N3': raw_n3}
        info, masks = {}, {}
        for key, camera, support in models:
            missing = camera is None
            if not missing:
                camera = camera.astype('<f2').astype('f')
                if not np.isfinite(camera).all():
                    missing = True
            if missing:
                camera, support = f5, 0.
            vote, enter, stay, rescue = decide(prev, cur, xy, f5, camera, support, memory[key])
            memory[key] = stay
            outputs[key+'_camera'] = camera
            outputs[key+'_vote'] = np.where(vote[..., None], camera, f5)
            outputs[key+'_single'] = np.where(enter[..., None], camera, f5)
            outputs[key+'_hybrid'] = np.where(stay[..., None], camera, f5)
            masks[key+'_single'], masks[key+'_hybrid'] = enter, stay
            if key == 'sparse':
                masks['sparse_rescue'] = rescue
                outputs['sparse_rescue'] = np.where(rescue[..., None], camera, f5)
                masks['sparse_border'] = stay | rescue
                outputs['sparse_border'] = np.where((stay | rescue)[..., None], camera, f5)
            info[key] = dict(missing=missing, support=float(support), chosen=int(stay.sum()),
                             retained=int((stay & ~enter).sum()))
        yield outputs, info, masks
