"""Procedural motion-only tests. No inference, cached outputs or detector calls.

Relative foreground speed is measured in background coordinates. The first
four patterns are narrow fences moving by 1, 1, 2 and 2 pixels per step.
"""
import numpy as np

KEYS = tuple(range(80, 88))
LENGTH = 10
SIZE = 256
# Camera velocity, initial world centre, foreground velocity relative to camera.
_TRACKS = {
    80: ((0, 2),  (121,134), ( 1, 0)),
    81: ((2, 0),  (108,155), ( 0,-1)),
    82: ((0,-1),  (150,146), (-2, 0)),
    83: ((-3,0),  (150,132), ( 0, 2)),
    84: ((2, 1),  ( 92,148), ( 5, 0)),
    85: ((-3,0),  (189,134), (-11,0)),
    86: ((3,-1),  ( 50,175), (14,-6)),
    87: ((-5,2),  (212,144), (-18,0)),
}


def _background(k,x,y):
    rng = np.random.default_rng(24711+k)
    if k == 80:
        # One-pixel intensity transitions moving across one-pixel rails.
        z = .18 + .69*((x+y)%3 == 0)
    elif k == 81:
        z = .46 + .016*np.cos(.5*x+.03*y)
    elif k == 82:
        return (np.eye(3,dtype='f')[(x//2 + y//3)%3]*.91 + .04)
    elif k == 83:
        z = .40 + .018*((x//5 + y//5)%2)
    elif k == 84:
        z = .47 + .36*np.cos(.019*(x+3)*y)
    elif k == 85:
        z = .21 + .51*((x%11 < 6) ^ (y%8 < 4))
    elif k == 86:
        z = .34 + .25*np.sin(.27*y + 4*np.cos(.085*x))
    else:
        z = .12 + .65*rng.random((13,18))[y%13,x%18]
    tint = np.ones(3) if k in (81,83) else rng.uniform(.69,1.06,3)
    return np.clip(z[...,None]*tint + rng.normal(0,.003,(*x.shape,1)),0,1).astype('f')


def _fence(k,x,y):
    # Coordinates local to a rigid foreground. All masks stay inside the canvas.
    if k == 80:
        return (abs(x)<71)&(abs(y)<68)&((x%8==0)|(abs(y)==58))
    if k == 81:
        return (abs(x)<75)&(abs(y)<61)&((y%9<2)|(abs(x)==65))
    if k == 82:
        return (abs(x)<69)&(abs(y)<64)&(((x+y//7)%11<2)|(abs(y)<2))
    if k == 83:
        return (abs(x)<68)&(abs(y)<57)&(((y-x//5)%10==0)|(abs(x)==58))
    if k == 84:
        return (abs(x)<52)&(abs(y)<65)&(((x+y)%23<2)|((x-y)%23<2))
    if k == 85:
        return (abs(x)<43)&(abs(y)<62)&((x%13<5)|(abs(y)<6))
    if k == 86:
        return (abs(x)<38)&(abs(y)<51)&((abs(x)<14)|(y%15<3))
    return (abs(x)<31)&(abs(y)<53)&((abs(y)<36)|(x%8<3))


def _shift(arr,dx,dy):
    return np.roll(arr,(dy,dx),axis=(0,1))


def scene(k,empty=False):
    if k not in KEYS:
        raise ValueError('expected a motion test key in 80..87')
    (dx,dy),(x0,y0),(vx,vy) = _TRACKS[k]
    y,x = np.mgrid[:SIZE,:SIZE]
    base = _background(k,x,y)
    # The light flickers on and off independently of both visibility and speed.
    lamp = (abs(y-29)<14)&(abs(x-(60+15*(k-80)))<23)
    out = {name:[] for name in ('x','fg','path','exposed','fast')}
    for t in range(LENGTH):
        u = max(t-2,0)
        bx,by = dx*t,dy*t
        cx,cy = bx+x0+vx*u,by+y0+vy*u
        xx,yy = x-cx,y-cy
        fg = _fence(k,xx,yy) & (not empty)
        frame = base.copy()
        if t in ((4,5,6,9) if k%2==0 else (5,6,7)):
            frame[lamp] = .09*frame[lamp] + np.array([.85,.34,.015])
        frame = _shift(frame,bx,by)
        if k in (81,83):
            frame[fg] = .499 if k==81 else .441
        else:
            tint = np.roll([.08,.84,.15],k%3)
            band = ((xx[fg]+yy[fg])%19<2)[:,None]
            frame[fg] = tint*.85 + .14*band
        new = np.zeros_like(fg)
        flash = np.zeros_like(fg)
        if t:
            old = _shift(out['fg'][-1],dx,dy)
            new = old & ~fg
            change = np.max(abs(frame-_shift(out['x'][-1],dx,dy)),axis=-1)
            flash = ~old & ~fg & (change>24/255)
        for name,a in zip(out,(frame,fg,[[bx,by],[cx,cy]],new,flash)):
            out[name].append(a)
    return {name:np.stack(values) for name,values in out.items()}


def _test():
    from inputs import vector
    for k in KEYS:
        c,e = scene(k),scene(k,empty=True)
        x,fg = c['x'],c['fg']
        assert x.shape==(10,256,256,3) and x.dtype==np.float32
        assert 0 <= x.min() <= x.max() <= 1
        assert np.array_equal(x[~fg],e['x'][~fg])
        assert not e['fg'].any() and not e['exposed'].any()
        assert not c['exposed'][:3].any() and c['exposed'][3:].any((1,2)).all()
        assert np.array_equal(c['fast'],e['fast'])
        assert np.flatnonzero(c['fast'].any((1,2))).tolist()==([4,7,9] if k%2==0 else [5,8])
        path = c['path']
        assert path.shape == (10,2,2) and path.dtype.kind=='i'
        assert np.all(np.diff(path[:,1]-path[:,0],axis=0)[2:]==_TRACKS[k][2])
        def world(a):
            return np.stack([_shift(b,*-p) for b,p in zip(a,path[:,0])])
        assert not (world(fg).any(0)&world(c['fast']).any(0)).any()
        mv = vector(c,k,'exact')
        for t in range(1,LENGTH):
            step = path[t,1]-path[t-1,1]
            assert np.array_equal(fg[t],_shift(fg[t-1],*step))
            assert np.array_equal(x[t,fg[t]],_shift(x[t-1],*step)[fg[t]])
            assert (mv[t,fg[t]]==-step).all()
            assert (mv[t,~fg[t]]==path[t-1,0]-path[t,0]).all()
        for case in ('half','noise'):
            v = vector(c,k,case)
            assert v.shape == (10,256,256,2) and v.dtype == np.float32 and np.isfinite(v).all()
    print('80..87 OK')


if __name__=='__main__':
    _test()
