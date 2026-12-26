"""CPU proxy for full-screen history loss. No input from the old captures enters the predictions."""
import argparse
import json
from pathlib import Path
import numpy as np

Y = np.array([.2126, .7152, .0722], np.float32)
L = np.array([.25, .50, .25], np.float32)


def half(x):
    # Empirical model of image storage in the software Vulkan captures. Not an API guarantee.
    v = x.astype(np.float16)
    return np.where(abs(v) > abs(x), np.nextafter(v, np.zeros_like(v)), v).astype(np.float32)


def rgb(x):
    return np.rint(np.clip(half(x), 0, 1) * 255)


def smooth(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def mix(x, y, w):
    return x + w*(y-x)


def star(x):
    return [np.roll(x, s, axis=i) for i in (0, 1) for s in (-1, 1)]


def mean4(x):
    return .25*sum(star(x))


def maxabs(x):
    return np.max(abs(x), axis=-1, keepdims=True)


def tile(surface):
    j, i = np.mgrid[:216, :384]
    grain = (13*i+7*j) % 11
    weave = ((i//8 + j//7) & 1)*9
    line = ((i % 53 < 3) | (j % 37 < 2))*24
    if surface == 'dark':
        v = 9 + i//36 + weave + grain + line
        channels = v, v+3, v+6
    elif surface == 'mid':
        v = 76 + (i+2*j)//18 + grain + weave + line
        channels = v+10, v+3, v
    else:
        warm = ((i//32 + j//23) & 1) != 0
        channels = (np.where(warm, 174, 33)+grain+line,
                    np.where(warm, 51, 117)+weave+line,
                    np.where(warm, 38, 168)+grain+weave)
    return half(np.stack(channels, axis=-1).astype(np.float32)/255.)


def netop(x, net):
    edge = np.clip(x-mean4(x), -.14, .14)
    if net == 'alt':
        c = np.array([-.31, .29, .17], dtype=np.float32)
        e = x*(1-x)*(c+.58*(x[..., [2, 0, 1]]-.48))-.19*edge
    else:
        c = np.array([.22, .12, -.16], dtype=np.float32)
        e = x*(1-x)*(c+.42*(x[..., [1, 2, 0]]-.5))+.24*edge
    return half(np.clip(x+e, 0, 1))


def confidence(x):
    l = (x@Y)[..., None]
    p, q, r, s = star(l)
    def ridge(a, b):
        return np.maximum(l-np.maximum(a, b), np.minimum(a, b)-l)
    return 1-smooth(.04, .16, np.maximum(ridge(p, q), ridge(r, s)))


def v3(x, a, b):
    one = np.clip(x+a, 0, 1)
    two = np.clip(one+b, 0, 1)
    d = two-one
    delta = d*.5*(1-smooth(.04, .16, maxabs(d)))
    l = (two@Y)[..., None]
    mid = smooth(.015, .095, l)*(1-smooth(.82, .985, l))
    room = np.where(delta > 0, 1-two, two)
    limit = np.where(delta == 0, 2, np.maximum(room-1./2048., 0)/np.maximum(abs(delta), 1e-6))
    gain = np.minimum(.0195/np.maximum(maxabs(delta), 1e-6), .8*np.min(limit, axis=-1, keepdims=True))
    return two+delta*confidence(x)*mid*np.minimum(1, gain)


def h(x):
    return np.clip(.5*x, -.0195, .0195)


def cap(x):
    return np.clip(x, -2/255., 2/255.)


def display(x, a, b, fresh, missing):
    """A wide invalidation makes V3's joined share approximately .6 times the fresh share."""
    out = v3(x, a, b)
    k = smooth(.12, .24, (x@L)[..., None])
    spread = np.ptp(x, axis=-1, keepdims=True)
    g = smooth(5./255., 14./255., spread)
    u = smooth(3.001/255., 5./255., spread)
    d = [maxabs(x-v) for v in star(x)]
    rest = sum(d)-np.maximum.reduce(d)
    w = np.maximum(smooth(.02/255., .30/255., rest), smooth(12./255., 20./255., spread))
    sa, sb = h(a), h(b)
    da = (mean4(sa)-sa)*(not missing)
    db = (mean4(sb)-sb)*(not missing)
    hp = mean4(h(fresh))-h(fresh)
    def opp(z):
        return z-np.mean(z, axis=-1, keepdims=True)
    old = g*(-.125*sa+.95*sb)+1.75*u*db+opp(g*(.45*sa-.95*sb)+u*(.625*da-.25*db))
    tone = w*(.19*sa+.3095*sb+.105*da+1.12*db+opp(.0975*sa-.21575*sb+.27*da+.13*db))
    high = .25*sa+.32*sb+db+.125*da
    limited = np.clip(.25*sa+.32*sb, -1.75/255., 1.75/255.)+db+.125*da
    arc = np.clip(.375*sa+.1875*sb, -1.9375/255., 1.9375/255.)+.5*da+.5*db
    def frame(low, bright, fweight, detail=0.):
        val = mix(low, bright, k) + missing*detail*hp
        return rgb(out+cap(mix(val, .55*fresh, missing*fweight)))
    k4 = (k*k)*(k*k)
    radius = np.max(np.maximum.reduce([x, *star(x)]), axis=-1, keepdims=True)-np.min(np.minimum.reduce([x, *star(x)]), axis=-1, keepdims=True)
    q = smooth(6.001/255., 24./255., radius)
    t = smooth(6.001/255., 11./255., radius)
    span = q*(-.125*sa+.95*sb)+1.75*t*db+opp(q*(.45*sa-.95*sb)+t*.625*da)
    lead = .625*sa-.125*sb+.875*da+.25*db
    weight = smooth(2./255.,3.5/255.,np.min(abs(sa),-1,keepdims=True))
    soft = mix(.1875*sa+.375*sb-.125*da+.875*db,1.25*sa-.75*sb+.875*da+.25*db,weight)
    w2 = np.maximum(smooth(3.001/255.,11./255.,rest),smooth(12./255.,20./255.,spread))
    slope = w2*(.19*sa+.3095*sb+.105*da+1.12*db+opp(.0975*sa-.21575*sb+.27*da+.13*db))
    normal=.1875*sa+.375*sb-.125*da+.875*db
    strong=1.25*sa-.75*sb+.875*da+.25*db
    guard=normal+weight*np.clip(strong-normal,-1.5/255.,1.5/255.)
    variants = {
        'V3': rgb(out),
        'balance': frame(old, high, mix(g, 1., k)),
        'tone': frame(tone, high, mix(w, 1., k)),
        'pulse': frame(old, limited, k4, 1.25*u),
        'beam': frame(tone, limited, k4),
        'arc': frame(tone, arc, k4, .5*w),
        'lead': frame(tone, lead, k4),
        'span': frame(span, high, k4),
        'pivot': frame(span, lead, k4),
        'soft': frame(tone,soft,k4),
        'shade': frame(span,soft,k4),
        'slope': frame(slope,soft,k4),
        'guard': frame(tone,guard,k4),
        'plain': frame(old,guard,k4,1.25*u),
        'fence': frame(u*tone,guard,k4),
        'drift': frame(tone, .75*sa-.25*sb+.25*da+.625*db, k4),
        'pivotB': frame(span, .75*sa-.25*sb+.25*da+.625*db, k4),
        'shift75': frame(tone, .75*sa-.25*sb+.875*da+.25*db, k4),
    }
    return {m:y[5:-5, 5:-5] for m,y in variants.items()}


def predict():
    rows = {}
    for net in ('base', 'alt'):
        for surface in ('dark', 'mid', 'colour'):
            x = tile(surface)
            a = netop(x, net)-x
            b = netop(half(x+a), net)-half(x+a)
            # Reset through both passes occurs at t=0. Sade then schedules t%2.
            ref = display(x, a, b, a, False)
            even = display(x, a, .6*a, a, True)
            odd = display(x, .6*a, a, a, True)
            second = display(x, a, a, a, False)
            for name in ref:
                e, f, s = [z[name]-ref[name] for z in (even, odd, second)]
                assert e.shape == (206, 374, 3)
                def avg(v):
                    return float(np.mean(v, dtype=np.float64))
                vals = [avg(abs(v)) for v in (e, f, s)]
                vals += [avg((abs(s-f)+abs(s)-abs(f)))/10.,
                         (avg((s-f)**2+s*s)/5.)**.5]
                rows[(net, surface, name)] = dict(zip(
                    ('fall1', 'flash5_1', 'flash5_2', 'flash5_away', 'flash5_temporal'), vals, strict=True))
    return rows


def check(rows, folder, prefix='center', controls=('V3', 'balance')):
    # Validate only after all values have been computed. Controls never enter the prediction.
    residuals = []
    for net in ('base', 'alt'):
        path = Path(folder) / f'{prefix}-{net}.txt'
        for line in path.read_text().splitlines():
            tag, *rest = line.split()
            if tag != 'AAGE':
                continue
            surface, event, method, *ages = rest
            if method not in controls or event not in ('fall', 'flash5'):
                continue
            row = rows[(net, surface, method)]
            cols = ['fall1'] if event == 'fall' else ['flash5_1', 'flash5_2']
            residuals.extend(abs(row[c]-float(ages[i])) for i,c in enumerate(cols))
    assert len(residuals) == 18*len(controls)
    print(prefix, 'matched values', len(residuals), 'max abs difference', max(residuals))
    return max(residuals)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--controls', type=Path)
    p.add_argument('--out', type=Path)
    args = p.parse_args()
    rows = predict()
    if args.controls:
        assert check(rows, args.controls) < .0001
    print('net surface method | differences vs V3: fall first, flash5 first, second, away, temporal')
    for key, vals in rows.items():
        net, s, m = key
        ref = rows[(net, s, 'V3')]
        if m != 'V3':
            print(net, s, m, *[round(vals[c]-ref[c], 6) for c in vals])
    if args.out:
        args.out.write_text(json.dumps({'/'.join(k):v for k,v in rows.items()}, indent=2, allow_nan=False)+'\n')
