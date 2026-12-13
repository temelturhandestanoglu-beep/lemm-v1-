"""Replay unmodified F5 WARP fields and depthless N3 on identical 8-bit frames."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / 'tests/motion'))
import n3_prototip as n  # noqa: E402
import transitions  # noqa: E402
import wide  # noqa: E402

SCENES = ('fast', 'reversal', 'slow', 'layers', '720p')
ANGLES = [0, 1, 3, 6, 10, 13, 13, 10, 6, 3, 1, 0]


def load_scene(path, scene):
    with np.load(path, allow_pickle=False) as data:
        frames, flow = data['frames'], data['flow']
    if scene == '720p':
        images, truth = wide.plane(1280, 720, ANGLES, 1280)
    elif scene == 'layers':
        images, truth = transitions.test.layers()
    else:
        angles = {'fast': [-20 + 4*i for i in range(12)],
                  'reversal': [0, 2, 4, 8, 14, 16, 12, 6, 0, -6, -8, -8, -5, -2],
                  'slow': [-5 + 1.15*i for i in range(12)]}
        images, truth = transitions.room(angles[scene])
    if frames.dtype != np.uint8 or not np.array_equal(images, frames):
        raise ValueError(f'{scene}: WARP frames differ from the reference geometry')
    if flow.shape != frames.shape + (2,) or flow.dtype != np.float16 or not np.isfinite(flow).all():
        raise ValueError(f'{scene}: invalid F5 vectors')
    return frames, flow, truth


def regions(scene, t, vis, ids, x):
    obj = ids == 8
    yield 'all', vis
    yield 'background', vis & ~obj
    yield 'object', vis & obj
    if scene == 'layers':
        yield 'thin', vis & obj & (x >= 160 + 9*t + 173)
    elif scene == '720p':
        yield 'thin', vis & obj & (x - (t-3)*int(.016*vis.shape[1]) > .55*vis.shape[1])


def evaluate(scene, frames, flow, truth, estimates):
    """Geometry, visibility and object IDs are used only on the scoring side."""
    h, w = frames.shape[1:]
    y, x = np.indices((h, w))
    errors, steps = {}, []
    previous = None
    for t, (out, focal) in enumerate(estimates, 1):
        original = flow[t].astype('f')
        out = out.astype('<f2').astype('f')
        if not np.isfinite(out).all():
            raise ValueError(f'{scene}: invalid guide at frame {t}')
        gt, vis, ids = truth[t-1]
        ref, delta = original - gt, out - gt
        distance = np.linalg.norm(delta, axis=-1)
        row = dict(frame=t, focal_px=focal, visible=int(vis.sum()), epe=float(distance[vis].mean()))
        for key, mask in regions(scene, t, vis, ids, x):
            errors.setdefault(key, []).append(distance[mask])
        if previous is not None:
            # Same nearest-surface rule as tests/motion/transitions.py.
            prev_ref, prev_delta, prev_vis = previous
            u = np.clip(np.rint(np.nan_to_num(x+gt[..., 0])).astype(int), 0, w-1)
            v = np.clip(np.rint(np.nan_to_num(y+gt[..., 1])).astype(int), 0, h-1)
            ok = vis & prev_vis[v, u]
            before = np.linalg.norm(ref-prev_ref[v, u], axis=-1)[ok] > 1
            after = np.linalg.norm(delta-prev_delta[v, u], axis=-1)[ok] > 1
            row.update(tracked=int(ok.sum()), jumps=int(after.sum()),
                       new_jumps=int((~before & after).sum()), removed=int((before & ~after).sum()))
        previous = ref, delta, vis
        steps.append(row)
    if len(steps) != len(truth):
        raise ValueError('Incomplete sequence')
    summary = {k: sum(step.get(k, 0) for step in steps)
               for k in ('tracked', 'jumps', 'new_jumps', 'removed')}
    for key, pieces in errors.items():
        data = np.concatenate(pieces)
        summary[key] = dict(n=int(data.size), epe=float(data.mean(dtype=float)),
                            p95=float(np.percentile(data, 95)), over4=int((data > 4).sum()))
    return dict(summary=summary, frames=steps)


def estimate(frames, seed, fov):
    n.H, n.W = frames.shape[1:]
    n.DERINLIKSIZ = True
    rng = np.random.default_rng(seed)
    depth = np.full((n.H, n.W), .5)
    focus = n.odak_piksel(n.W, fov) if fov is not None else n.odak_piksel(n.W, 70) * 1.15
    history = None
    prev = frames[0].astype('f') / 255.0
    for frame in frames[1:]:
        cur = frame.astype('f') / 255.0
        _, out, _, history, _ = n.kare_akisi(cur, prev, depth, history, rng, focus, sabit=fov is not None)
        focal = math.exp(history[6]) if history is not None else None
        if fov is not None and focal is not None and not math.isclose(focal, focus):
            raise ValueError('Fixed focal length changed')
        yield out, focal
        prev = cur


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('warp', type=Path, help='Directory with fast, slow, reversal and layers NPZs')
    parser.add_argument('wide', type=Path, help='motion-720.npz')
    parser.add_argument('output', type=Path)
    parser.add_argument('--scene', choices=SCENES, nargs='+', default=SCENES)
    parser.add_argument('--seed', type=int, default=1)
    parser.add_argument('--mode', choices=('auto', 'profile', 'f5'), default='profile')
    parser.add_argument('--fov', type=float, help='Use one fixed horizontal FOV for all profiles')
    args = parser.parse_args()
    if args.fov is not None and args.mode != 'profile':
        parser.error('--fov applies to profile mode only')
    args.output.mkdir(exist_ok=True, parents=True)
    for scene in args.scene:
        path = args.wide if scene == '720p' else args.warp / (scene + '.npz')
        frames, flow, truth = load_scene(path, scene)
        fov = None
        if args.mode == 'profile':
            # The two-layer translation scene has no lens. Use the nominal 70 degree profile.
            fov = math.degrees(2*math.atan(.5/.72)) if scene == '720p' else 70.0
            if args.fov is not None:
                fov = args.fov
        estimates = ((v, None) for v in flow[1:]) if args.mode == 'f5' else estimate(frames, args.seed, fov)
        result = evaluate(scene, frames, flow, truth, estimates)
        result.update(scene=scene, mode=args.mode, fov=fov, seed=args.seed, shape=list(frames.shape),
                      source_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        suffix = f'-{args.fov:g}deg' if args.fov is not None else ''
        name = f'{scene}-{args.mode}{suffix}-{args.seed}.json'
        (args.output / name).write_text(json.dumps(result, indent=2, allow_nan=False)+'\n', encoding='utf-8')
        s = result['summary']
        missing = sum(r['focal_px'] is None for r in result['frames']) if args.mode != 'f5' else '-'
        print(f"{name} EPE {s['all']['epe']:.5f} >4 {s['all']['over4']} "
              f"J {100*s['jumps']/s['tracked']:.3f}% fallback {missing}", flush=True)


if __name__ == '__main__':
    main()
