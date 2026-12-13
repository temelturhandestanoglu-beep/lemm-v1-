"""Controlled XeFG experiment. Same frames, flat depth, four sources of motion. No product changes."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import midpoints as mid
import f5_probe
from midpoints import s, cross

NAME = cross.NAME


def materials(name):
    """World-anchored plaster, running-bond brick, fluted posts, framed wood and a bright strip."""
    for t in range(len(s.YAW)):
        ids = s.labels(name, t)
        out = np.empty(ids.shape, 'f')
        for i, z in enumerate(s.WORLD):
            x, y = s.surface(name, t, i)
            take = ids == i if i != 2 else ids >= 2
            u, v = np.broadcast_to(x, take.shape)[take], y[take]
            if i == 0:
                # Fine joints and broad areas of nearly flat plaster under soft, uneven light.
                row = np.floor(v / .47)
                ox = u + .59 * (row % 2)
                col = np.floor(ox / 1.18)
                du, dv = ox % 1.18, v % .47
                joint = np.minimum(np.minimum(du, 1.18-du), np.minimum(dv, .47-dv))
                shade = .76 + .17*np.cos(u*.48+v*.29) - .06*np.sin(u*.83-v*.77)
                brick = 122 + 13*np.sin(2.4*col+1.78*row) + 6*np.cos(5*u+4*v)
                brick += 13*np.exp(-dv*35) - 19*np.exp(-(.47-dv)*35)
                brick += np.clip((.03-joint)*80, 0, 1)*(197-brick)
                value = np.where(v < -1.9, 190 + 3*np.cos(1.3*u), brick)
                value = np.where(np.abs(v+1.9) < .095, 66, value)
                value = np.where(v > 2.1, 80 + 9*np.cos(1.36*u+v), value)
                out[take] = value*shade
            elif i == 1:
                d = np.where(u < 0, (u+2.06)/.139, (u-1.81)/.111)
                out[take] = 167 + 36*d + 14*np.cos(12*d) + 6*np.cos(5*v) - 40*(np.abs(v+1.15)<.05)
            else:
                u -= s.actor(t)
                grain = 6*np.cos(59*u + 1.3*np.sin(v*4+u)) + 3*np.sin(104*u + 3*v)
                value = 43 + grain + 12*(u+.95) + 6*np.cos(4*v)
                rim = np.minimum(.95-np.abs(u), 1.73-np.abs(v-.28))
                value = np.where(rim < .075, 21, np.where(rim < .105, 126, value))
                value = np.where((np.abs(v+.52)<.037) | (np.abs(v-1.1)<.037), 30, value)
                out[take] = np.where(ids[take] == 3, 230, value)
        v, u = np.nonzero(ids == -2)
        out[v, u] = np.where(((u//14+v//6) % 2) == 0, 237, 29)
        yield np.rint(out.clip(0, 255)).astype('u1')


def prepare(variant):
    if variant not in ('noise', 'materials'):
        raise ValueError(variant)
    cross.setup()
    if variant == 'materials':
        s.render = materials
    return np.stack(list(s.render(NAME))), mid.halfway()


def vectors(n):
    # Current to previous in pixels. Extrapolate the same surface even if occluded/off-screen.
    flow = np.zeros((n, s.H, s.W, 2), '<f2')
    for t in range(1, n):
        gt, valid, ids = s.reference(NAME, t)
        flow[t] = gt
        assert valid.any() and np.isfinite(flow[t]).all() and not flow[t][ids == -2].any()
    assert np.max(np.abs(flow[3, :, :, 0])) > 10  # camera pauses, panel keeps moving
    return flow


def stock(tmp, images):
    frames = np.concatenate([np.repeat(images[:1], 6, axis=0), images])
    exe = f5_probe.build(tmp, 'original')
    assert not f5_probe.probe(tmp, exe, 'base', frames)
    return np.fromfile(tmp/'input.rgba.out', '<f2').reshape(-1, s.H, s.W, 2)[-len(images):]


def digest(plane):
    return hashlib.sha256(np.ascontiguousarray(plane)).hexdigest()


def run(variant, exe, out):
    images, truth = prepare(variant)
    flow = vectors(len(images))
    if exe is None:
        print(variant, digest(images), digest(flow), digest(np.stack([im for im, _ in truth])))
        return
    out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / 'truth.npz', inputs=images, target=np.stack([im for im, _ in truth]),
                        labels=np.stack([labels for _, labels in truth]))
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for key in ('zero','geometry','opposite','f5'):
            field = {'zero': lambda: np.zeros_like(flow), 'geometry': lambda: flow,
                     'opposite': lambda: -flow, 'f5': lambda: stock(tmp, images)}[key]()
            assert field.shape == flow.shape and np.isfinite(field).all()
            frames = np.stack(mid.capture(tmp, exe, images, field))
            assert len(frames) == len(truth) == 8
            # Keep exact repeats, should XeFG choose to show an endpoint.
            repeat = [sum(np.array_equal(im, images[i+j]) for i, im in enumerate(frames)) for j in (0, 1)]
            row = dict(variant=variant, source=key, inputs=digest(images), field=digest(field),
                       target=digest(np.stack([im for im, _ in truth])), output=digest(frames), repeat=repeat)
            print(json.dumps(row), flush=True)
            (out/(key+'.json')).write_text(json.dumps(row, indent=2))
            np.savez_compressed(out/(key+'.npz'), frames=frames)


if __name__ == '__main__':
    run(sys.argv[1], None if sys.argv[2] == 'check' else Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
