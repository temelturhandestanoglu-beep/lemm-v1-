"""Paired colour and light transitions on a dark textured wall.

Use from the ayrim directory with:
    python3 -B transitions.py --candidate candidates.py --out evidence/transitions.json
The two arms move together. Only eight input frames differ. The last six are
identical, but the camera and ambient light keep changing. All scores use
world points, in 0..255 RGB units. FP16, Look, invalid history, and GPU cost
are outside this full-trust CPU diagnostic.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys

for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'
import numpy as np

HERE = Path(__file__).resolve().parent
WARM, ACTIVE, POST = 6, 8, 6
EVENTS = ('colour', 'overlap', 'shadow')
CAMERAS = ('right', 'left', 'turn')
KINDS = ('raw', 'rounded')
WEIGHTS = np.array([.25, .50, .25])
PIXELS = 38 * 22


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def offset(camera, t):
    if camera == 'turn':
        # Slow down over two frames, then return along the same path.
        return -.125*t*t if abs(t) <= 2 else -.5 - .625*(abs(t)-2)
    return (.625 if camera == 'right' else -.625)*t


def scene(d, t, off, event):
    # Procedural wall fixed in world space. Both arms see an ongoing drift in illumination.
    x, y = d.q.C+off, d.q.R
    plaster = 1.4*np.sin(.91*x+.21*y) + 1.1*np.cos(.47*x-1.28*y)
    joints = 3.8*np.exp(-((np.mod(x+.11*y, 18)-9)/.85)**2)
    wall = 255.*d.wall(off) + (5.+plaster-joints)[..., None]
    drift = 2.3*np.cos(.091*x+.13*y-.33*t) + 1.7*np.sin(.23*t-.042*x)
    wall += drift[..., None]*np.array([1., .96, .88])
    if event is not None and -ACTIVE <= t < 0:
        # Eight moderate changes with a smooth onset and exit. A final nonzero step
        # makes the last old-light direction well-defined on the entire tracked area.
        u = (t+ACTIVE+1)/(ACTIVE+1)
        envelope = np.sin(np.pi*u)
        band = .55+.45*np.exp(-((x+.28*y-(29.+37.*u))/18.)**2)
        if event == 'colour':
            # Equal weighted brightness before quantization. Warm to cool and back to neutral.
            hue = 11.*envelope*np.cos(np.pi*u)*band
            change = hue[..., None]*np.array([1., -.25, -.5])
            assert np.max(abs(change@WEIGHTS)) < 1.e-12
        elif event == 'overlap':
            first = np.array([36., 17., 5.])
            second = np.array([4., 16., 32.])
            cross = d.q.smooth(.20, .80, u)
            change = (envelope*band)[..., None]*(first+cross*(second-first))
        else:
            # Broad moving shadow. Preserve chromatic surface detail.
            change = -wall*(.63*envelope*band)[..., None]
        wall += change
    assert 0.5 < wall.min() and wall.max() < 96.
    return np.rint(wall)/255.


def track_both(d, array, off):
    # Quantize individual camera pixels before resampling, not the tracked signal.
    return np.stack((d.track(array, off), d.track(np.rint(array), off)))


def render(d, op, phase, camera, event):
    state = prior = None
    rows, inputs = [], []
    total = WARM+ACTIVE+POST
    for i in range(total):
        t = i-WARM-ACTIVE
        off = offset(camera, t)
        dx = off-offset(camera, t-1) if i else 0.
        x = scene(d, t, off, event)
        args, state = d.step(x, op, (i+phase) % 2, dx, state)
        # The control arm must follow the previously checked independent state machine.
        if event is None:
            prior = d.verify_state(args, op, i, phase, prior, state)
        if i < WARM:
            continue
        inputs.append(x)
        out = d.evaluate(args)  # Also tests invariance to a fake fourth input.
        if event is not None:
            # Compute the stateless target only after candidate evaluation.
            target = x
            for _ in range(3):
                target = d.q.model(target, op)
            out = np.concatenate((out, 255.*target[None]))
        rows.append(track_both(d, out, off))
    return np.stack(rows), np.stack(inputs)


def scores(err):
    # Axes: frame, method, wall y, wall x, channel.
    assert err.ndim == 5 and err.shape[2:] == (22, 38, 3)
    def avg(a):
        return a.mean(axis=(0, 2, 3, 4))
    def rms(a):
        return np.sqrt(avg(a*a)).tolist()
    delta = np.diff(err, axis=0)
    chroma = err[..., [0, 2]]-err[..., 1:2]
    luma = (err@WEIGHTS)[..., None]
    away = np.maximum(0., .5*(abs(delta)+np.diff(abs(err), axis=0)))
    # Excess signed path length counts reversals even around a nonzero offset.
    variation = np.sum(abs(delta), axis=0, keepdims=True)
    direct = abs(err[-1:]-err[:1])
    back = np.maximum(0., (variation-direct)/(2*len(delta)))
    assert np.all(avg(back) <= avg(away)+1.e-10)
    return dict(rms=rms(err), color=rms(chroma), luma=rms(luma),
                step=rms(delta), color_step=rms(np.diff(chroma, axis=0)),
                luma_step=rms(np.diff(luma, axis=0)), away=avg(away).tolist(),
                back=avg(back).tolist(), peak=abs(err).max(axis=(0, 2, 3, 4)).tolist())


def compare(d, clean, event, camera):
    control, x = clean
    values, z = event
    np.testing.assert_array_equal(z[ACTIVE:], x[ACTIVE:])
    assert all(np.any(a != b) for a, b in zip(x[:ACTIVE], z[:ACTIVE]))
    off = offset(camera, -1)
    # Last pre-release RGB at each tracked world point, not a scene-wide constant.
    direction = d.track((255.*(z[ACTIVE-1]-x[ACTIVE-1]))[None], off)[0]
    assert np.min(np.linalg.norm(direction, axis=-1)) > 0.
    pair = values[ACTIVE:, :, :-1]-control[ACTIVE:]
    np.testing.assert_array_equal(pair[-1], 0.)
    # This second error also detects a method that suppresses the edit itself.
    target = values[:, :, :-1]-values[:, :, -1:]
    result = {}
    for j, label in enumerate(KINDS):
        e = pair[:, j]
        hist = d.metrics(e, direction)
        pair_stats = scores(e)
        for name in ('rms', 'color', 'away', 'peak'):
            np.testing.assert_allclose(pair_stats[name], hist[name], atol=1.e-10, rtol=0.)
        pair_stats.update(hist)
        result[label] = dict(pair=pair_stats, target=scores(target[:, j]))
    return result


def check(d):
    d.selfcheck()
    # Tracking must reproduce the same linear world field for both signs and at the turn.
    reference = np.stack((d.q.C, d.q.R, d.q.C+2*d.q.R), axis=-1)[None]
    for cam in CAMERAS:
        for t in range(-WARM-ACTIVE, POST):
            off = offset(cam, t)
            assert 6 < 25-off and 63-off < d.q.W-6
            observed = d.track(reference+[off, 0., off], off)
            np.testing.assert_allclose(observed, reference[:, 12:34, 25:63], rtol=0., atol=1.e-13)
    # A smooth disappearance creates step energy but no growth. A one-code revival creates both.
    e = np.broadcast_to(np.array([[6, 0, 0, 0, 0, 0], [2, 1, 0, 1, 0, 1]]).T[:, :, None, None, None],
                        (6, 2, 22, 38, 3)).astype(float)
    values = scores(e)
    for name, expected in [('step', [6/np.sqrt(5), 1.]), ('away', [0., .4]), ('back', [0., .4])]:
        np.testing.assert_allclose(values[name], expected, rtol=0., atol=1.e-12)
    # A truly duplicated history must agree at every time step, including both quantizations.
    a, inputs = render(d, d.q.MODELS[0], 0, 'turn', None)
    b, repeated = render(d, d.q.MODELS[0], 0, 'turn', None)
    np.testing.assert_array_equal(a, b)
    np.testing.assert_array_equal(inputs, repeated)


def main():
    if not __debug__:
        raise RuntimeError('Run without Python optimization so validation is enabled.')
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--lab', type=Path, default=HERE.parent/'bagimsiz')
    cli.add_argument('--quiet', type=Path)
    cli.add_argument('--candidate', type=Path)
    cli.add_argument('--batch', default='batch')
    cli.add_argument('--out', type=Path, default=Path('evidence/transitions.json'))
    cli.add_argument('--smoke', action='store_true', help='One model and phase. Do not write a report.')
    args = cli.parse_args()
    lab = args.lab.resolve()
    quiet = (args.quiet or lab.parent/'koruma/quiet/quiet.py').resolve()
    source = lab/'directional.py'
    d = load_module(source, 'paired_directional')
    d.q = d.load(quiet, 'paired_quiet')
    d.batch = lambda t: {}
    files = dict(script=Path(__file__).resolve(), directional=source, quiet=quiet)
    if args.candidate:
        files['candidate'] = args.candidate.resolve()
        d.batch = getattr(d.load(files['candidate'], 'paired_candidate'), args.batch)
    hashes = {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in files.items()}
    check(d)
    cases = {name: {} for name in EVENTS}
    ops = d.q.MODELS[:1] if args.smoke else d.q.MODELS
    phases = (0,) if args.smoke else (0, 1)
    for op in ops:
        for phase in phases:
            for camera in CAMERAS:
                key = f'{op}/{phase}/{camera}'
                clean = render(d, op, phase, camera, None)
                for event in EVENTS:
                    values = render(d, op, phase, camera, event)
                    cases[event][key] = compare(d, clean, values, camera)
            print(op, phase, 'passed', flush=True)
    if args.smoke:
        return
    all_rows = [v for group in cases.values() for v in group.values()]
    mean = d.combine(all_rows)
    by_event = {e:d.combine(list(group.values())) for e, group in cases.items()}
    by_camera = {camera:d.combine([v for group in cases.values() for k,v in group.items()
                                   if k.endswith('/'+camera)]) for camera in CAMERAS}
    runs = len(ops)*len(phases)*len(CAMERAS)
    streams = runs*(1+len(EVENTS))
    n = len(all_rows)
    counts = dict(pairs=n, streams=streams, steps=streams*(WARM+ACTIVE+POST),
                  warmup=WARM, event=ACTIVE, post=POST, pixels=PIXELS,
                  paired_frames=n*POST, paired_transitions=n*(POST-1),
                  target_frames=n*(ACTIVE+POST), target_transitions=n*(ACTIVE+POST-1))
    result = dict(names=d.NAMES, hash=hashes, batch=args.batch, counts=counts,
                  mean=mean, by_event=by_event, by_camera=by_camera, cases=cases)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, allow_nan=False)+'\n')
    print(counts, d.NAMES)
    for metric in ('rms', 'step', 'away', 'back'):
        print(metric, np.round(mean['raw']['pair'][metric], 6))


if __name__ == '__main__':
    main()
