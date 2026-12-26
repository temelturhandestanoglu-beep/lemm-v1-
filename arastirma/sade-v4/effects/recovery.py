"""Isolate the Sade display equation in the zero-support limit. No GPU calls."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def check_sources(root):
    # The equations below cover the specified limit only. Fail on source drift.
    fast = 'third_party/mochizuki/windows/shaders/renodx-fast/'
    for path, expected in (
        (fast+'il.comp', '1862401e3660e04885a8fb3f4e128c10400061afbf084e990dfed2f65c074053'),
        (fast+'pair_boost.glsl', '05b8f7776b77489f50fffd9c33ed27c3350a2e440dd63d8a8a3c3585924ef7f6'),
        ('tests/fast217.comp', '2eff1c991ec7bb037b8f4139de1ac9521f3cf18b03f0e5a5fbfb73711cd17fa5'),
    ):
        content = (root/path).read_bytes().replace(b'\r\n', b'\n')
        if hashlib.sha256(content).hexdigest() != expected:
            raise RuntimeError('check equations against '+path)


def sat(z):
    return np.clip(z, 0., 1.)


def smooth(a, b, z):
    t = sat((z-a)/(b-a))
    return t*t*(3.-2.*t)


def peak(z):
    return np.max(np.abs(z), axis=-1, keepdims=True)


def edit(x, alt):
    # tests/fast217.comp on spatially uniform patches (edge=0).
    if alt:
        return sat(x+x*(1.-x)*([-.31, .29, .17]+.58*(x[:, [2, 0, 1]]-.48)))-x
    return sat(x+x*(1.-x)*([.22, .12, -.16]+.42*(x[:, [1, 2, 0]]-.50)))-x


def display(x, a, b, strength):
    # Flat proxy, no grading or ridge; use actual V3 clipping and RGB ceiling.
    first = sat(x+a)
    base = sat(x+a+b)
    if strength == 2:
        return base
    d = base-first
    delta = d*.5*(1.-smooth(.04, .16, peak(d)))
    y = np.sum(base*[.2126, .7152, .0722], axis=-1, keepdims=True)
    mid = smooth(.015, .095, y)*(1.-smooth(.82, .985, y))
    room = np.where(delta > 0, 1.-base, base)
    limit = np.where(np.abs(delta) > 0,
                     np.maximum(room-1./2048., 0.)/np.maximum(np.abs(delta), 1e-6), 2.)
    gain = np.minimum(.0195/np.maximum(peak(delta), 1e-6), .8*np.min(limit, axis=-1, keepdims=True))
    return sat(base+delta*mid*np.minimum(1., gain))


def probe(x, alt, slot, strength):
    f = edit(x, alt)
    second = edit(x+f, alt)
    target = display(x, f, second, strength)
    # Fresh is f in either phase: when all fills vanish, Put = X.
    a, b = (.6*f, f) if slot else (f, .6*f)
    old = display(x, a, b, strength)
    # Rejected hypothesis E1: only first frame, current display, common RGB
    # multiplier, <=1/255 per channel, no extra samples, no history writes.
    delta = .1*f
    cand = sat(old+delta*np.minimum(1., (1./255.)/np.maximum(peak(delta), 1e-6))) if strength == 3 else old
    if strength == 2:
        assert np.array_equal(cand, old)
    assert np.all(np.isfinite(cand)) and np.max(np.abs(cand-old)) <= 1./255.+1e-12
    # When full trust returns and fits=1, the other slot is used as is.
    next_frame = display(x, f, f, strength) if slot else display(x, f, second, strength)
    if not slot:
        assert np.array_equal(next_frame, target)
    # From frame three the uniform time-invariant test map has fully settled.
    mae = lambda y: np.mean(np.abs(y-target), axis=1)*255.
    err, trial, nxt = map(mae, (old, cand, next_frame))
    step = lambda y: np.mean(np.abs(y-next_frame))*255.
    qerr = lambda y: np.sum(np.abs(np.rint(y*255)-np.rint(target*255)), axis=1)
    worst = int(np.argmax(trial-err))
    return dict(n=len(x), v3_first=err.mean(), e1_first=trial.mean(),
                v3_second=nxt.mean(), e1_second=nxt.mean(), v3_step=step(old), e1_step=step(cand),
                worse_count=int(np.sum(trial > err + 1e-9)),
                worse_u8_count=int(np.sum(qerr(cand) > qerr(old))),
                worst_increase=(trial-err)[worst],
                worst_rgb=np.rint(x[worst]*255).astype(int).tolist())


def reveal(width):
    # Interior vertical strip of trust=0, rest trust=1; exact binary levels.
    # Evaluate all 64 horizontal offsets, with no screen-border clamping.
    start = np.arange(64)[:, None]+128
    p = start+np.arange(width)+.5
    left = np.floor(p/64.-.5)*64.
    # Both contributing level-6 cells must fit the strip (fraction never zero).
    hit = (left >= start) & (left+128 <= start+width)
    assert np.all(~hit | ((p-9 > start) & (p+9 < start+width)))
    assert hit.sum() == max(width-127, 0)*64
    return dict(width=width, zero_support_fraction=hit.mean(),
                alignments_with_zero=int(hit.any(axis=1).sum()))


def run(root):
    check_sources(root)
    samples = np.arange(16, 241, 8, dtype=np.float64)/255.
    x = np.stack(np.meshgrid(samples, samples, samples, indexing='ij'), axis=-1).reshape(-1, 3)
    out = {'kind':'analytic flat-patch limit; no game, GPU or trained network',
           'test_map':{}, 'vertical_strip':{}}
    for alt, label in ((False,'fast217'), (True,'alternate')):
        for strength in (2, 3):
            for slot, phase in enumerate('AB'):
                result = probe(x, alt, slot, strength)
                assert (result['v3_second'] > 0) == bool(slot)
                out['test_map'][f'{label}_{strength}_{phase}'] = result
    out['E1_worse_count'] = sum(r['worse_count'] for r in out['test_map'].values())
    out['E1_worse_u8_count'] = sum(r['worse_u8_count'] for r in out['test_map'].values())
    out['E1_rejected'] = max(out['E1_worse_count'], out['E1_worse_u8_count']) > 0
    for speed in (960, 3840, 7680):
        for fps in (30, 45, 60, 90, 120):
            out['vertical_strip'][f'{speed}px_s_{fps}fps'] = reveal(round(speed/fps))
    # Zero vectors, same surface. V3's colour veto alone guarantees Trust=0
    # if either threshold is reached. Other tests can reject additional pixels.
    def rejects(curr, prev, edge, n):
        dif = np.abs(curr-prev)/255.
        # n=1 for uniform colours, 9 for the 3x3 average of a checkerboard.
        bad = np.maximum(smooth(.025, .10, np.abs((curr-prev) @ [.2126,.7152,.0722])/255./n),
                         smooth(.04, .15, peak(dif)[:, 0]-.18*edge/255.))
        return int(np.sum(bad >= 1.))
    flat = np.rint(255*x).astype(int)
    unsmeared = np.array([[16]*3, [240]*3])
    smeared = (13*unsmeared+12*unsmeared[::-1]+12)//25
    out['zero_by_colour_veto_at_return'] = {
        'blur_flat': rejects(flat, (flat*25+12)//25, 0., 1.),
        'last_blast_flat': rejects(flat, (flat+255)//2, 0., 1.),
        'red_flat': rejects(flat, (flat+[224, 12, 12])//2, 0., 1.),
        'blur_checker_of_two': rejects(unsmeared, smeared, 224., 9.),
    }
    assert out['zero_by_colour_veto_at_return']['blur_flat'] == 0
    assert out['zero_by_colour_veto_at_return']['blur_checker_of_two'] == 2
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=Path.cwd())
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError('run without -O')
    def concise(v):
        if isinstance(v, dict):
            return {k: concise(x) for k, x in v.items()}
        return round(float(v), 8) if isinstance(v, (float, np.floating)) else v
    print(json.dumps(concise(run(args.root)), indent=2, allow_nan=False))
