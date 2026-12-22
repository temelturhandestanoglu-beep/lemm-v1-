"""Independent procedural clips, deterministic paired and twin reconstructions."""
import numpy as np

KEYS = tuple(range(60, 68))
LENGTH, SIZE = 10, 256
# Background step and object centres relative to the background. Warm-up holds
# centre 0, or centre 1 for twins. All histories coincide in RGB from t=3.
_TRACK = {
    60: ((0, 0),  range(86,102,2), (145,)*8),                    # dark silhouette
    61: ((1, 0),  range(158,150,-1), (144,)*8),                  # slow grille
    62: ((9, 1),  range(140,36,-13), (152,)*8),                  # camera right
    63: ((-8,-2), range(113,209,12), (146,)*8),                  # camera left
    64: ((2, 2),  range(47,199,19), (118,125,132,139,146,153,160,167)),
    65: ((0, 0),  (61,85,109,133,157,181,156,131), (157,)*8),  # reversal
    66: ((-2,1),  (172,163,154,145,136,127,118,109), range(107,187,10)),
    67: ((3,-1),  (71,91,118,139,155,169,154,135), (183,168,153,138,123,108,122,136)),
}


def _shift(a, dx, dy):
    return np.roll(a, (dy, dx), axis=(0, 1))


def _surface(k, x, y):
    rng = np.random.default_rng(20261222 + k)
    if k == 60:
        z = .82 + .12 * np.cos(.055*x + .07*y)
    elif k == 61:
        z = .14 + .61 * ((x % 9 == 0) | (y % 7 == 0))
    elif k == 62:
        palette = np.array([[.99,.01,.02], [.01,.99,.09], [.1,.02,.99],
                            [.99,.03,.94], [.02,.94,.98], [.99,.91,.03]], 'f')
        return palette[(x//24 + 2*(y//29)) % 6]
    elif k == 63:
        tile = rng.random((16,32))
        z = .13 + .62 * tile[y%16,x%32]
    elif k == 64:
        z = .36 + .19 * np.sin(.22*y + 4*np.sin(.04*x)) + .15 * np.cos(.13*x - .17*y)
    elif k == 65:
        z = .15 + .56 * (((x + 2*y) % 17 < 6) ^ (y % 25 < 5))
    elif k == 66:
        return np.eye(3, dtype='f')[(x//5 + y//13) % 3] * .96 + .02
    else:
        z = .48 + .19 * np.sin(.3*np.hypot(x-119,y-143)) + .1 * np.cos(.095*(x+y))
    rgb = z[...,None] * rng.uniform(.7,1.05,3) + rng.normal(0,.016,(*x.shape,1))
    return np.clip(rgb,0,1).astype('f')


def _object(k, x, y):
    if k == 60:
        return (abs(x) < 34) & (abs(y) < 68) & (abs(x) + abs(y) < 89)
    if k == 61:
        return (abs(x) < 48) & (abs(y) < 60) & ((x % 16 < 3) | (abs(y) < 4))
    if k == 62:
        return (abs(x) < 27) & (abs(y) < 51)
    if k == 63:
        return (x/31)**2 + (y/53)**2 < 1
    if k == 64:
        return (abs(x-y//5) < 31) & (abs(y) < 52) & ((x+y) % 14 > 1)
    if k == 65:
        return (abs(x) < 42) & (abs(y) < 65) & ((x + abs(y)//2 < 34) | (y > 10))
    if k == 66:
        return (abs(y) < 45) & (abs(x) < 48) & ((y % 11 < 4) | (abs(x) < 13))
    return (x*x + y*y < 45**2) & (x*x + y*y > 24**2)


def scene(k, empty=False, twin=False):
    if k not in KEYS or (empty and twin):
        raise ValueError('expected 60..67 and exactly one scene mode')
    (dx,dy), px,py = _TRACK[k]
    y,x = np.mgrid[:SIZE,:SIZE]
    bg = _surface(k,x,y)
    light = ((x-178)**2 + (y-30)**2 < 21**2) & (k in (60,65))
    out = {n:[] for n in ('x','fg','path','exposed','fast','age')}
    for t in range(LENGTH):
        u = max(t-2,int(twin))
        bx,by = t*dx,t*dy
        cx,cy = px[u]+bx,py[u]+by
        frame = _shift(bg,bx,by)
        if t >= 4 and k in (60,65):
            glow = (.82,.43,.06) if t < 7 else (.03,.32,.9) if t < 9 else (.01,.05,.09)
            frame[light] = frame[light]*.08 + glow
        xx,yy = x-cx,y-cy
        fg = _object(k,xx,yy) & (not empty)
        if k == 60:
            frame[fg] = [.014,.019,.032]
        else:
            tint = np.roll([.86,.22,.052],k%3)
            band = ((2*xx[fg] - yy[fg]) % (5+k%6) < 2)[:,None]
            frame[fg] = tint*.73 + .26*band
        exposed = np.zeros_like(fg)
        fast = np.zeros_like(fg)
        age = np.zeros_like(fg,'u1')
        if t >= 3:
            old = _shift(out['fg'][-1],dx,dy)
            exposed = old & ~fg
            fast = ~old & ~fg & (abs(frame-_shift(out['x'][-1],dx,dy)).max(-1)>24/255)
            prev = _shift(out['age'][-1],dx,dy)
            age = np.where((prev>0)&(prev<6)&~fg,prev+1,0).astype('u1')
            age[exposed | fast] = 1
        for name,value in zip(out,(frame,fg,[[bx,by],[cx,cy]],exposed,fast,age)):
            out[name].append(value)
    return {n:np.stack(a) for n,a in out.items()}


def _test():
    import cv2
    cv2.setNumThreads(1)
    for k in KEYS:
        c,e,z = scene(k),scene(k,empty=True),scene(k,twin=True)
        assert c['x'].shape == (10,256,256,3) and c['x'].dtype == np.float32
        assert 0 <= c['x'].min() <= c['x'].max() <= 1
        assert np.array_equal(c['x'][3:],z['x'][3:])
        assert np.array_equal(c['x'][~c['fg']],e['x'][~c['fg']])
        assert np.array_equal(c['fast'],e['fast'])
        assert not c['exposed'][:3].any() and c['exposed'][3:].any((1,2)).all()
        assert not z['exposed'][:4].any() and not e['fg'].any()
        assert np.flatnonzero(c['fast'].any((1,2))).tolist() == ([4,7,9] if k in (60,65) else [])
        def world(key):
            return np.stack([_shift(a,*-p) for a,p in zip(c[key],c['path'][:,0])])
        fg,rgb = world('fg'),world('x')
        never = ~fg.any(0) & ~world('fast').any(0)
        keep = world('exposed')[3] & ~fg[3:].any(0)
        assert (rgb[3:,keep] == rgb[3,keep]).all()
        # Every retained location has a same-distance never-occluded control.
        for t in range(3,10):
            d = cv2.distanceTransform((~c['fg'][t]).astype('u1'),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
            d = _shift(np.rint(d).astype('i'),*-c['path'][t,0])
            keep &= np.bincount(d[never],minlength=512)[d] > 0
        assert keep.sum() > 200, (k,keep.sum())
        print(k, int(keep.sum()))


if __name__ == '__main__':
    _test()
