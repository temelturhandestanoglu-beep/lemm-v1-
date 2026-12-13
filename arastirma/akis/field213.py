"""Lab-only current-to-previous guide and opaque HUD audit. No product shader is overwritten."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trial213 as trial
from trial213 import build, lab, s, NAME, mid
import hud213


def interior():
    # Compile the candidate only in the temporary WARP target. Keep all original vetoes and both
    # 5x5 tests. Permit an interior vote for strong, fast camera motion with a bad engine endpoint.
    program = (build.AMD / 'EdgeGuide.hlsl').read_text()
    edits = {
        'if (outside) InterlockedOr(failed,1);': '''
    bool interior=false;
    if (valid && strong && !retry && !outside && Model[10]>=.72)
    {
        float2 v0=Flow.Load(int3(p,0)),m0=project(p);
        if (inside(p+m0) && length(m0)>width*.018 && length(m0-v0)>4.)
        {
            float c0=luma(Current.Load(int3(p,0)));
            interior=abs(c0-old(p+v0))>10 && abs(c0-old(p+m0))<5;
        }
    }
    if (outside || interior) InterlockedOr(failed,1);''',
        '(!outside && !retry) || protectedPixel(p)': '(!outside && !retry && !interior) || protectedPixel(p)',
    }
    for anchor, edit in edits.items():
        assert program.count(anchor) == 1
        program = program.replace(anchor, edit)
    return program


def arcade(h):
    # Held out from tuning. Striped wall, foreground posts and a moving sign. Translation by a
    # texture period aliases the wall at integer times. The midpoint is deliberately different.
    s.H, s.W = h, h*16//9
    trial.cross.setup()
    s.F = np.float32(1510*h/1440)
    s.X = (np.arange(s.W, dtype='f')+.5-s.W/2)/s.F
    s.Y = (np.arange(s.H, dtype='f')[:, None]+.5-s.H/2)/s.F
    s.WORLD = (15., 4.5, 7.7)
    s.YAW = (0., 0., 0., 4.25, -1.50)
    s.actor = lambda t: np.float32(-.83+.34*t)

    def pose(name, t):
        yaw = np.deg2rad(s.YAW[t])
        return tuple(map(np.float32, (np.cos(yaw), np.sin(yaw), (0, .24, .48, .53, .65)[t], 0)))

    def render(name):
        for t, image in enumerate(lab.materials(name)):
            u, v = s.surface(name, t, 0)
            band = (s.labels(name, t) == 0) & (v < -1.45) & (v > -3.35)
            image[band] = np.broadcast_to(np.where(u % .24 < .12, 76, 167), band.shape)[band]
            yield image

    s.pose, s.render = pose, render
    return np.stack(list(render(NAME))), mid.halfway()


def audit(h, engine, name, key, images, truth, base, output):
    # Count harm pixel-by-pixel. Neither a correct mask elsewhere nor an improvement on a
    # different surface can cancel a newly damaged pixel here.
    totals = np.zeros(6, dtype='i8')
    mask = False
    for t, (target, ids) in enumerate(truth, 1):
        mask = hud213.opaque_overlay(images, t, mask)
        world = ids >= 0
        old = abs(base[t-1].astype('i2')-target)
        new = abs(output[t-1].astype('i2')-target)
        changed = base[t-1] != output[t-1]
        totals += [(world & mask).sum(), (world & changed).sum(), (world & (new > old)).sum(),
                   (world & (new < old)).sum(), (~world & changed).sum(),
                   np.count_nonzero(np.where(mask, images[t], base[t-1]) != output[t-1])]
    print('WORLD', h, engine, name, key, *totals, flush=True)


def run(exe, engine, h, group):
    with TemporaryDirectory() as root:
        tmp = Path(root)
        alt = tmp / 'alt'
        alt.mkdir()
        original = build.build(tmp, edge=True)
        candidate = build.build(alt, edge=True, lab_guide=interior())
        groups = {'a': ['materials', 'noise'], 'b': ['dark', 'fog'], 'c': ['arcade']}
        for name in groups[group]:
            images, truth = arcade(h) if name == 'arcade' else trial.scene(name, h)
            raw, old = trial.motion(tmp, original, engine, images, 16)
            control, new = trial.motion(tmp, candidate, engine, images, 16)
            assert np.array_equal(raw, control)
            del control
            print('COVERAGE', h, engine, name, *(int(np.any(x != y, axis=-1).sum())
                  for x, y in [(old, raw), (new, raw), (old, new)]), flush=True)
            cache, frames = {}, {}
            for hud in (False, True):
                if hud:
                    (tmp / 'off.test').unlink()
                else:
                    (tmp / 'off.test').touch()
                for key, field in [('raw', raw), ('old', old), ('new', new)]:
                    sig = (hud, lab.digest(field))
                    if sig not in cache:
                        cache[sig] = trial.capture(tmp, exe, images, field, False)
                    frames[key + ('_hud' if hud else '')] = cache[sig]
                    if hud:
                        audit(h, engine, name, key, images, truth, frames[key], cache[sig])
            trial.save(engine, name, images, truth, frames)
            del frames, cache, images, truth, raw, old, new, field


if __name__ == '__main__':
    run(Path(sys.argv[1]).resolve(), sys.argv[2], int(sys.argv[3]), sys.argv[4])
