"""Compare previous and candidate RenoDX shaders with continuously moving occluders."""
import argparse
import os
import tempfile
from pathlib import Path

import numpy as np

import compare

W, H, FRAMES = 128, 48, 18
SCENES = ('control', 'sandstone', 'pines', 'lake', 'city', 'parade', 'cave', 'wheat')
FILTERS = ('film', 'local')
CUTS = np.array([7 + i % 2 for i in range(len(SCENES))])
Y, X = np.mgrid[:H, :W]
U, V = X - W*.5, Y - H*.5


def phase(t):
    return 2*np.pi*t/FRAMES


def transform(s, t, near):
    q = phase(t)
    if near:
        return 24*np.sin(q+s), 4*np.cos(2*q+s*.5), .28*np.sin(q+.1*s)
    return 6*np.sin(q+s*.2), 1.75*np.cos(q+.3*s), .072*np.sin(q+s*.5)


def warp(s, t, near):
    """Current texture coordinates and backward flow for one rotating layer."""
    x, y, a = transform(s, t, near)
    ox, oy, b = transform(s, t-1, near)
    u = (U-x)*np.cos(a) + (V-y)*np.sin(a)
    v = -(U-x)*np.sin(a) + (V-y)*np.cos(a)
    return u, v, np.stack([ox+u*np.cos(b)-v*np.sin(b)-U, oy+u*np.sin(b)+v*np.cos(b)-V], -1)


def advect(mask, flow):
    xx = np.rint(X + flow[..., 0]).astype(int)
    yy = np.rint(Y + flow[..., 1]).astype(int)
    return mask[yy.clip(0,H-1), xx.clip(0,W-1)] & (xx>=0) & (xx<W) & (yy>=0) & (yy<H)


def rgb(a, b, c):
    return np.stack((a, b, c), -1)


def colour(x):
    return np.rint(x).clip(0, 255).astype('u1')


def draw(s, t):
    u, v, flow = warp(s, t, False)
    x, y, fg = warp(s, t, True)
    q = phase(t)
    tex = (.32*np.sin(.108*u+.076*v) + .27*np.cos(.19*v+.05*u)
           + .15*np.sin(.66*v-.3*u) + .15*np.cos(.30*u+.19*v))
    light = 5*np.cos(q+.3*s)
    back = rgb(138+67*tex+v*.45, 122+57*tex+v*.22, 96+43*tex-v*.21) + light
    front = rgb(82+9*np.sin(.18*x)+33*tex, 65+17*tex, 53+13*tex) + light
    delta = np.array([38, -26, 24])
    edge = np.maximum(abs(x)-11, abs(y)-19)
    scene = SCENES[s]
    if scene == 'sandstone':
        edge = np.hypot((x+7)*.86, y*1.12)-16
        edge = np.minimum(edge, np.maximum(abs(x-10)-6, abs(y+4)-11))
    elif scene == 'pines':
        edge = np.minimum(abs(x+y*.125)-3.6, abs(x-y*.45+10)-1.7)
        canopy = 1/(1+np.exp((v+9+3*np.sin(.18*u)+2*np.cos(.47*u))*1.4))
        back = rgb(54+31*tex, 116+56*tex, 64+28*tex) + canopy[...,None]*[83,40,130]
    elif scene == 'lake':
        waves = 4*np.sin(.25*u+q+v*1.3)+6*np.sin(.52*v-2*q)
        back = rgb(56+24*tex+waves, 115+39*tex+waves, 143+38*tex+waves)
        front = front + [112, 29, 13]
        edge = np.maximum(abs(x)-26, abs(y+.01*x*x)-4)
    elif scene == 'city':
        edge = np.maximum(abs(x)-12, abs(y-1)-21)
        windows = np.maximum(np.cos(.54*u)+.17,0)*np.maximum(np.sin(.47*v)-.25,0)
        back = rgb(35+21*tex, 39+19*tex, 52+31*tex) + windows[...,None]*[170,130,86]
        front = front - [58, 31, 26]
    elif scene == 'parade':
        edge = np.minimum(np.hypot(x,y+10)-6, np.hypot(x*.72,y*.45-6)-10)
        edge = np.minimum(edge, abs(x+18+.15*y)-1.25)
    elif scene == 'cave':
        edge = np.minimum(np.hypot(x*.71,y*1.23)-13, np.hypot(x+25,y+8)-5)
        back = rgb(23+13*tex, 29+17*tex, 37+18*tex)
        front = front*.4
        delta = np.array([4, 3, 6])
    elif scene == 'wheat':
        edge = np.minimum(abs(x+np.sin(y*.14)*2)-1.75, abs(x-13+.27*y)-.65)
        back = rgb(177+39*tex, 150+33*tex, 83+25*tex)
        front = front + [91, 77, 37]
        delta = np.array([8, -6, 5])

    alpha = np.clip(.5-edge, 0., 1.)
    a = colour(back + alpha[...,None]*(front-back))
    b = colour(back + alpha[...,None]*(front+delta-back)) if s and t < CUTS[s] else a
    assert np.array_equal(a,b) == (s == 0 or t >= CUTS[s])
    mv = np.where((alpha>.5)[...,None], fg, flow)
    if not t:
        mv *= 0
    return a, b, mv, np.where(alpha>.5,.24,.83), alpha, flow


def generate(path):
    reveal = np.zeros((len(SCENES), FRAMES, H, W), bool)
    ongoing = np.zeros_like(reveal)
    valid = (X>4) & (X<W-5) & (Y>4) & (Y<H-5)
    with path.open('wb') as out:
        for s, cut in enumerate(CUTS):
            for t in range(FRAMES):
                a, b, mv, z, alpha, bg = draw(s, t)
                for image in (a, b):
                    out.write(np.dstack([image, np.full_like(X,255)]).astype('u1').tobytes())
                out.write(mv.astype('<f2').tobytes())
                out.write(z.astype('<f4').tobytes())
                # Distinguish every moving edge from the strip that opens at convergence.
                if t and s:
                    ongoing[s,t] = valid & advect(previous,bg) & (alpha==0)
                if t == cut-1:
                    old = alpha >= .5
                if s and cut <= t < cut+4:
                    old = advect(old,bg) & (alpha==0)
                    reveal[s,t] = valid & old
                previous = alpha >= .5
            if s:
                assert reveal[s].any() and ongoing[s].any()
    return reveal, ongoing


def read(path, tag, filt, mode, fp16):
    dtype = '<f2' if fp16 else 'u1'
    data = np.fromfile(path/f'{tag}-{filt}-{mode}', dtype=dtype)
    data = data.reshape(2, len(SCENES), FRAMES, H, W, 3)
    a, b = data.astype(np.float64)*(255./2.5375) if fp16 else data.astype(np.int16)
    assert np.array_equal(a[0], b[0]), 'Identical control changed'
    assert all(np.any(a[i,t-1] != b[i,t-1]) for i,t in enumerate(CUTS) if i)
    return a, b


def report(path, groups, masks, args):
    reveal, ongoing = masks
    post = np.arange(FRAMES)[None,:] >= CUTS[:,None]
    post[0] = False
    channels = 3*len(FILTERS)
    print(f'continuous reveal={reveal.sum()*channels} allUncover={ongoing.sum()*channels}'
          f' post={post.sum()*W*H*channels}')
    print('filter variant mode revealMAE revealChanged peak postMAE postChanged postPeak'
          ' realMAE uncoverMAE temporalMAE')
    failures = []
    baseline = {}
    for n in ('2', '3'):
        reference = {f: read(path, 'ref', f, 'real'+n, args.fp16)[0] for f in FILTERS}
        for tag, prefixes in groups.items():
            for prefix in prefixes:
                mode = prefix+n
                errors, quality = [], []
                for filt in FILTERS:
                    a, b = read(path, tag, filt, mode, args.fp16)
                    delta = np.abs(a-b)
                    if tag == 'ref':
                        assert not delta[post].any(), 'Reference retained earlier colours'
                    residual = a - reference[filt]
                    # Temporal differences never cross the reset between two scenes.
                    errors.append(delta)
                    quality.append([np.abs(residual[1:]).mean(), np.abs(residual[ongoing]).mean(),
                                    np.abs(np.diff(residual[1:], axis=1)).mean()])
                    print_row(filt, tag, mode, delta[reveal], delta[post], quality[-1])
                combined = np.concatenate(errors, axis=-1)
                means = np.mean(quality, axis=0)
                print_row('all', tag, mode, combined[reveal], combined[post], means)
                if tag == 'baseline':
                    baseline[mode] = means[0]
                if tag == 'candidate':
                    if args.strict and combined[reveal].any():
                        failures.append(f'{mode}: previous colour on newly exposed surfaces')
                    if args.strict_frame and combined[post].any():
                        failures.append(f'{mode}: previous colour in full frame')
                    if args.require_quality and means[0] > baseline[mode]:
                        failures.append(f'{mode}: mean error against real passes increased')
    return failures


def print_row(filt, tag, mode, reveal, post, quality):
    print(filt, tag, mode, f'{reveal.mean():.6f}', np.count_nonzero(reveal), f'{reveal.max():.5f}',
          f'{post.mean():.6f}', np.count_nonzero(post), f'{post.max():.5f}',
          *(f'{x:.6f}' for x in quality))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('previous', type=Path)
    p.add_argument('candidate', type=Path)
    p.add_argument('--paths', nargs='+', choices=['fast', 'depth', 'nomv'], default=['fast'])
    p.add_argument('--jobs', type=int, default=1)
    p.add_argument('--fp16', action='store_true', help='Use linear RGBA16F input and output')
    p.add_argument('--extrapolation', action='store_true', help='Also score the extrapolation reference')
    p.add_argument('--strict', action='store_true', help='Require exact equality in revealed areas')
    p.add_argument('--strict-frame', action='store_true', help='Require exact equality after RGB convergence')
    p.add_argument('--require-quality', action='store_true', help='Reject an increase in overall realMAE')
    args = p.parse_args()
    if not __debug__ or args.jobs < 1:
        p.error('Enable Python assertions and specify at least one job')
    for key in list(os.environ):
        if key.startswith('NR_IL_'):
            del os.environ[key]
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        masks = generate(path/'frames.bin')
        compare.build(path, args.fp16, dimensions=(W,H,FRAMES,len(SCENES)),
                      shader=Path(__file__).resolve().with_suffix('.comp'), filters=FILTERS)
        refs = ('real','ext') if args.extrapolation else ('real',)
        groups = compare.simulate(path, args, filters=FILTERS, references=refs)
        failures = report(path, groups, masks, args)
        if failures:
            raise SystemExit('\n'.join(failures))


if __name__ == '__main__':
    main()
