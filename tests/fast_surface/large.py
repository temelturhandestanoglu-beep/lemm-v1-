"""Probe old colour inside broad moving surfaces and on the exposed background.

Run large.py PREVIOUS CANDIDATE [--uhd] [--strict] with complete RenoDX SPIR-V sets.
Two six-frame histories differ in foreground colour until frame 3 (zero-based).
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np


F, CUT, ROWS = 6, 3, 64
SMALL = ('flat', 'texture', 'weak', 'fraction')


def rectangle(name, x, y, t):
    dx = 11.75 if name == 'fraction' else 12.
    shade = 3 if name in ('weak', 'fraction') else 105
    u, v = x-192-t*dx, y-128
    solid = (abs(u) < 125) & (abs(v) < 110)
    bg = np.stack([80+10*np.cos(x*.15), 100+25*np.sin(y*.1),
                   120+45*np.cos(.083*(x+y))], axis=2)
    fg = np.array([188., 111., 81.])
    if name != 'flat':
        fg = fg + (16*np.cos(.13*u+.11*v)+13*np.sin(.05*u-.21*v))[..., None]*[.88, .69, 1.]
    flow = np.zeros((*solid.shape, 2), '<f2')
    flow[solid, 0] = -dx
    return bg, fg, solid, flow, [-shade, 0, shade], None


def pillar(x, y, t):
    u, v = x+5.625*t, y+.375*t
    a, b = x-1880-23.625*t, y-1060+t
    radius = np.hypot(a*.97, np.maximum(abs(b)-365., 0.))
    alpha = np.clip(591-radius, 0, 1)
    light = 88+13*np.cos((u+v)*.053)+18*np.sin(u*.19)+11*np.cos(v*.33)
    bg = light[..., None]*[.72, .9, 1.08]+[17., 0., 41.]
    texture = 14*np.sin(a*.073+b*.023)+13*np.cos(b*.18)
    fg = texture[..., None]*[.84, .8, .92]+[205., 135., 64.]
    hud = (((abs(x-1920) < 2) & (abs(y-1080) < 27)) |
           ((abs(y-1080) < 2) & (abs(x-1920) < 27)))
    flow = np.empty((*alpha.shape, 2), '<f2')
    flow[:] = [5.625, .375]
    flow[alpha > .5] = [-23.625, 1.]
    flow[hud] = 0
    return bg, fg, alpha, flow, [-111, 5, 97], hud


def generate(path, name, w, h):
    frames = np.memmap(path, mode='w+', dtype='u1', shape=(F, 4, h, w, 4))
    for f in range(F):
        for row in range(0, h, ROWS):
            y, x = np.mgrid[row:min(row+ROWS, h), :w]
            scene = pillar(x, y, f-CUT) if name == 'pillar' else rectangle(name, x, y, f-CUT)
            bg, fg, alpha, flow, tint, hud = scene
            planes = frames[f, :, row:row+ROWS]
            for j in (0, 1):
                colour = fg+tint if j and f < CUT else fg
                if hud is None:
                    rgb = np.where(alpha[..., None], colour, bg)
                else:
                    rgb = bg+(colour-bg)*alpha[..., None]
                    rgb[hud] = 232
                planes[j, ..., :3] = np.rint(rgb).clip(0, 255)
                planes[j, ..., 3] = 255
            if f == 0:
                flow[:] = 0
            planes[2] = flow.view('u1')
            planes[3] = np.where(alpha > .5, .19, .82).astype('<f4').view('u1').reshape(-1, w, 4)
        assert np.array_equal(frames[f, 0], frames[f, 1]) == (f >= CUT)
    frames.flush()


def render(path, shaders, mode, key, w, h):
    run = subprocess.run([path/'fixture', 'tone.spv', shaders.resolve(), mode, key],
                         cwd=path, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if run.returncode or any(e in run.stdout for e in ('VUID-', 'SYNC-HAZARD', 'Validation Error', 'FAIL')):
        raise RuntimeError(f'{key} {mode}: {run.stdout}')
    if (path/key).stat().st_size != 2*F*h*w*3:
        raise RuntimeError(f'Unexpected readback size for {key} {mode}')
    data = np.memmap(path/key, mode='r', dtype='u1', shape=(2, F, h, w, 3))
    assert not np.array_equal(data[0, CUT-1], data[1, CUT-1]), (key, mode)
    return data


def measure(data, ref):
    # Measure the previous tint on both histories after convergence. Compare
    # the first history against Real throughout, including the moving edge.
    changed = total = peak = absolute = temporal = 0
    for y in range(0, data.shape[2], ROWS):
        a, b = data[:, :, y:y+ROWS].astype('i2')
        residual = a-ref[0, :, y:y+ROWS]
        absolute += int(abs(residual).sum())
        temporal += int(abs(np.diff(residual, axis=0)).sum())
        delta = abs(a[CUT:]-b[CUT:])
        changed += int(np.count_nonzero(delta))
        total += int(delta.sum())
        peak = max(peak, int(delta.max()))
    count = data[0, 0].size
    print(f'changed={changed}/{count*(F-CUT)} sum={total} peak={peak} '
          f'realMAE={absolute/(count*F):.9f} temporalMAE={temporal/(count*(F-1)):.9f}', flush=True)
    return changed, total


def check(path, args, name, n, w, h):
    ref = render(path, args.previous, 'real'+n, 'real', w, h)
    assert np.array_equal(ref[0, CUT:], ref[1, CUT:]), (name, n, 'real')
    scores = {}
    for key, mode in (('ext', 'ext'), ('previous', 'fast'), ('candidate', 'fast')):
        shaders = args.candidate if key == 'candidate' else args.previous
        data = render(path, shaders, mode+n, key, w, h)
        print(name, key+n, end=' ')
        scores[key] = measure(data, ref)
        del data
        (path/key).unlink()
    del ref
    (path/'real').unlink()
    assert scores['ext'][0] == 0, (name, n, 'ext')
    prev, new = scores['previous'][1], scores['candidate'][1]
    print(name, n, 'reduction', f'{100*(1-new/prev):.6f}%' if prev else 'undefined', flush=True)
    return scores['candidate'][0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--uhd', action='store_true', help='Run the 3840x2160 pillar instead of four 384x256 cases')
    parser.add_argument('--strict', action='store_true', help='Require exact candidate equality after convergence')
    args = parser.parse_args()
    if not __debug__:
        parser.error('Enable Python assertions')
    for key in list(os.environ):
        if key.startswith('NR_IL_'):
            del os.environ[key]
    import compare
    w, h = (3840, 2160) if args.uhd else (384, 256)
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp).resolve()
        compare.build(path, dimensions=(w, h, F, 1), shader=compare.HERE/'tone.comp', filters=('tone', 'alternate'))
        for name in (('pillar',) if args.uhd else SMALL):
            generate(path/'frames.bin', name, w, h)
            for n in ('2', '3'):
                if check(path, args, name, n, w, h):
                    failures.append(name+' '+n)
    if args.strict and failures:
        raise SystemExit('Previous colour still measurable in ' + ', '.join(failures))


if __name__ == '__main__':
    main()
