"""Paired WARP runs. Ground truth is never passed to a motion engine."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build
import extreme_score as score
import extremes as lab
from extremes import s, cross, mid, NAME

ORIGINAL = s.render
SUITE = ('materials', 'noise', 'fog', 'dark')
REGIONS = ('all', 'thin', 'moving_edge', 'revealed', 'HUD', 'entering', 'panel', 'trail')


def scene(name, height):
    s.H, s.W = height, height*16//9
    cross.setup()
    if name == 'unseen':
        import holdout213
        return holdout213.setup(height)
    s.F = np.float32(1720 * height/1440)
    s.X = (np.arange(s.W, dtype='f')+.5-s.W/2)/s.F
    s.Y = (np.arange(s.H, dtype='f')[:, None]+.5-s.H/2)/s.F
    # Moving panel during the stop, fast rotation and reversal from rest.
    s.YAW = (10., 7.25, 2.5, 2.5, 7.75)
    if name == 'noise':
        s.render = ORIGINAL
    elif name == 'materials':
        s.render = lab.materials
    else:
        assert name in ('fog', 'dark')
        def light(n):
            for t, image in enumerate(lab.materials(n)):
                ids = s.labels(n, t)
                gain = np.choose(ids.clip(0, 2), [.44, .83, .68]) if name == 'fog' else .42
                bias = 160 if name == 'fog' else 2
                out = np.rint((image.astype('f')-bias)*gain+bias).astype('u1')
                out[ids == -2] = image[ids == -2]
                yield out
        s.render = light
    return np.stack(list(s.render(NAME))), mid.halfway()


def depth(t):
    # Depth under the HUD comes from the underlying opaque surface, as in a depth buffer.
    c, sn, _, dz = s.pose(NAME, t)
    plane = np.zeros((s.H, s.W), dtype='i1')
    x, y = s.surface(NAME, t, 2)
    local = x - s.actor(t)
    plane[((np.abs(y-.28)<1.73) & (np.abs(local)<.95)) |
          ((np.abs(y)<1.3) & (np.abs(local-1.14)<.029))] = 2
    x, y = s.surface(NAME, t, 1)
    plane[((np.abs(x+2.06)<.139) | (np.abs(x-1.81)<.111)) & (y> -1.27)] = 1
    ids = s.labels(NAME, t)
    if s.labels.__module__ == 'holdout213':
        plane = np.minimum(s.labels(NAME, t, False), 2)
    assert ((ids == -2) | (plane == np.minimum(ids, 2))).all()
    z = (np.array(s.WORLD, 'f')[plane]-dz)/(c-sn*s.X)
    d = np.float32(1000/999.9)*(1-np.float32(.1)/z)
    assert (0 < d.min() < d.max() < 1) and np.allclose(.1/(1-d/(1000/999.9)), z, rtol=3e-5)
    return d.astype('<f4')


def motion(tmp, runner, engine, images, flags=0):
    if engine == 'geometry':
        return lab.vectors(len(images))
    with (tmp/'input.bin').open('wb') as out:
        for im in images:
            rgba = np.repeat(im[..., None], 4, axis=2)
            rgba[..., 3] = 255
            rgba.tofile(out)
    cmd = [runner, tmp, str(s.W), str(s.H), str(len(images)), engine]
    if flags:
        cmd.append(str(flags))
    subprocess.run(cmd, check=True, timeout=900)
    field = np.fromfile(tmp/'motion.bin', '<f2').reshape(len(images), s.H, s.W, 2)
    assert np.isfinite(field).all()
    if flags and flags != "series":
        guide = np.fromfile(tmp/'guide.bin', '<f2').reshape(field.shape)
        assert np.isfinite(guide).all()
        changes = np.any(guide != field, axis=-1)
        assert not changes[0].any()
        for t, pixels in enumerate(changes):
            assert not pixels[s.labels(NAME, t) == -2].any(), 'static HUD changed'
        print('FIELD', s.H, engine, flags, lab.digest(field), lab.digest(guide), changes.sum(axis=(1, 2)).tolist(), flush=True)
        return field, guide
    return field


def capture(tmp, exe, images, field, real):
    for p in tmp.glob('buffer-*.u8'):
        p.unlink()
    digest = hashlib.sha256()
    with (tmp/'planes.bin').open('wb') as out:
        for t, (im, flow) in enumerate(zip(images, field)):
            rgba = np.repeat(im[..., None], 4, axis=2)
            rgba[..., 3] = 255
            rgba.tofile(out)
            flow.astype('<f2', copy=False).tofile(out)
            z = depth(t) if real else np.full_like(im, .5, dtype='<f4')
            z.tofile(out)
            digest.update(z)
    p = subprocess.run([exe, 'study', str(s.W), str(s.H), str(len(images)), str(s.F)], cwd=tmp,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=720)
    lines = p.stdout.splitlines()
    rows = [x for x in lines if x.startswith('XeFG i=')]
    if p.returncode or len(rows) != len(images):
        print(p.stdout[-2600:], flush=True)
    p.check_returncode()
    assert len(rows) == len(images) and all('status=0 result=0 count=2 enabled=1' in r for r in rows[1:])
    print(next(x for x in lines if 'maxInterpolated=' in x), rows[-1], flush=True)
    assert len(list(tmp.glob('buffer-*.u8'))) == 2*len(images)-1
    def read(i):
        return np.fromfile(tmp/f'buffer-{i}.u8', 'u1').reshape(s.H, s.W)
    for t, image in enumerate(images):
        assert np.array_equal(read(2*t), image)
    frames = np.stack([read(2*t+1) for t in range(len(images)-1)])
    for i, frame in enumerate(frames):
        assert not np.array_equal(frame, images[i]) and not np.array_equal(frame, images[i+1])
    print('INPUT', lab.digest(images), lab.digest(field), digest.hexdigest(), 'OUTPUT', lab.digest(frames), flush=True)
    return frames


def evaluate(images, truth, frames):
    out = {k: {} for k in frames}
    for t, (target, ids) in enumerate(truth, 1):
        masks, delta = score.masks(t, ids, target, images)
        for key, data in frames.items():
            diff = data[t-1].astype('i2') - target
            for group in REGIONS:
                roi = masks[group]
                v = diff[roi]
                hits = 0
                if group == 'trail':
                    hits = int((2*v*np.sign(delta[roi]) >= np.abs(delta[roi])).sum())
                out[key].setdefault(group, []).append([v.size, int(np.abs(v).sum()), hits])
    return out


def save(engine, name, images, truth, frames):
    results = evaluate(images, truth, frames)
    for key, groups in results.items():
        flat = {g: np.sum(groups[g], axis=0).tolist() for g in REGIONS}
        print('SCORE', s.H, engine, name, key, json.dumps(flat, separators=(',', ':')), flush=True)
    obj = dict(inputs=lab.digest(images), truth=lab.digest(np.stack([i for i, _ in truth])),
               frames={k: lab.digest(v) for k, v in frames.items()}, scores=results)
    out = Path('scores')
    out.mkdir(exist_ok=True)
    (out/f'{engine}-{s.H}-{name}.json').write_text(json.dumps(obj))


FLAGS = {'expand': 2}


def series(tmp, exe, runner, engine, name, images, truth):
    # Run isolated variants from a single read-only source and only render each
    # byte-identical input once. XeFG is recreated for every distinct field.
    import hud213
    raw = motion(tmp, runner, engine, images, 'series')
    print('OFF', s.H, engine, name, lab.digest(raw), lab.digest(images), flush=True)
    cache, frames = {}, {}
    modes = dict(raw=0, camera=16, objects=4, reverse=8, trusted=12)
    if engine != 'f5':
        modes.update(combined=14)
        if name == 'unseen':
            modes.update(expand=2)
    for mode, flags in modes.items():
        arr = raw if not flags else np.fromfile(tmp/f'guide{flags}.bin', '<f2').reshape(raw.shape)
        assert np.isfinite(arr).all()
        changes = np.any(arr != raw, axis=-1)
        assert not changes[0].any()
        for t, pixels in enumerate(changes):
            assert not pixels[s.labels(NAME, t) == -2].any()
        signature = lab.digest(arr)
        print('FIELD', s.H, engine, flags, lab.digest(raw), signature,
              changes.sum(axis=(1,2)).tolist(), flush=True)
        if signature not in cache:
            cache[signature] = capture(tmp, exe, images, arr, False)
        else:
            print('REUSE', mode, signature, flush=True)
        frames[mode] = cache[signature]
        print('PAIR', mode, signature, lab.digest(frames[mode]), flush=True)
    if name == 'unseen':
        frames['depth'] = capture(tmp, exe, images, raw, True)
    # Post-interpolation test only. No reference labels until scoring.
    masks = []
    for t in range(1, len(images)):
        masks.append(hud213.opaque_overlay(images, t, masks[-1] if masks else False))
    for mode, base in [('hud', 'raw'), ('hud_all', 'trusted' if engine == 'f5' else 'combined')]:
        frames[mode] = hud213.restore(images, frames[base], masks)
    print('HUD', name, [(int((m & (ids == -2)).sum()), int((m & (ids != -2)).sum()))
                        for m, (_, ids) in zip(masks, truth)], flush=True)
    save(engine, name, images, truth, frames)


def main(exe, engine, height, mode, section="both"):
    with TemporaryDirectory() as d:
        tmp = Path(d)
        runner = None if engine == 'geometry' else build.build(tmp, portable=engine == 'ffx64', edge=mode != 'depth')
        if engine in ('ffx', 'ffx64') and section == '0':
            import run
            runs = run.run(runner, tmp, tmp, 'pan', False, [engine])
            if engine == 'ffx64':
                assert runs > .75
        if mode in ('series', 'sdk', 'switch'):
            names = [section]
        else:
            names = SUITE if section == 'both' else SUITE[int(section)::2]
        for name in names:
            print('SCENE', name, engine, height, flush=True)
            images, truth = scene(name, height)
            if mode == 'sdk':
                # Independent contexts use identical images, motion and flat depth
                # as the no-UI jobs. Verify their SHA-256s before comparing.
                raw = motion(tmp, runner, engine, images, 'series')
                flags = 12 if engine == 'f5' else 14
                joined = np.fromfile(tmp/f'guide{flags}.bin', '<f2').reshape(raw.shape)
                frames = {}
                for key, field in [('hud_sdk', raw), ('hud_sdk_all', joined)]:
                    frames[key] = capture(tmp, exe, images, field, False)
                    print('PAIR', key, lab.digest(field), lab.digest(frames[key]), flush=True)
                save(engine, name, images, truth, frames)
                continue
            if mode in ('series', 'switch'):
                if name == 'unseen' or mode == 'switch':
                    import importlib.util
                    spec = importlib.util.spec_from_file_location("old", Path('baseline/arastirma/akis/build.py').resolve())
                    orig = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(orig)
                    with TemporaryDirectory() as folder:
                        old = orig.build(Path(folder), portable=engine=='ffx64')
                        before = motion(tmp, old, engine, images)
                    off = motion(tmp, runner, engine, images)
                    assert off.tobytes() == before.tobytes()
                    print('CTRL OFF-BYTES', s.H, engine, lab.digest(off), flush=True)
                    if mode == 'switch':
                        def rgba(program, field):
                            capture(tmp, program, images, field, False)
                            records = []
                            for i in range(2*len(images)-1):
                                file = tmp/f'rgba-{i}.bin'
                                assert file.stat().st_size == 4*s.W*s.H
                                records.append(hashlib.sha256(file.read_bytes()).hexdigest())
                                file.unlink()
                            return records
                        old = rgba(exe.with_name('prior.exe'), before)
                        (tmp/'off.test').touch()
                        disabled = rgba(exe, off)
                        assert disabled == old
                        print('CTRL RGBA-OFF', s.H, engine, len(old), hashlib.sha256(''.join(old).encode()).hexdigest(), flush=True)
                        (tmp/'off.test').unlink()
                        (tmp/'cycle.test').touch()
                        cycled = rgba(exe, off)
                        diffs = [i for i, pair in enumerate(zip(old, cycled)) if pair[0] != pair[1]]
                        print('CTRL RGBA-CYCLE changed', s.H, engine, diffs, flush=True)
                        # Third input supplies the first opaque layer. Disable before input four.
                        assert diffs == [3], diffs
                        continue
                    del off, before
                series(tmp, exe, runner, engine, name, images, truth)
                continue
            if mode == 'depth':
                field = motion(tmp, runner, engine, images)
                frames = {k: capture(tmp, exe, images, field, k == 'depth') for k in ('raw', 'depth')}
            else:
                raw = motion(tmp, runner, engine, images)
                active, field = motion(tmp, runner, engine, images, FLAGS[mode])
                assert raw.tobytes() == active.tobytes(), 'raw engine changed'
                frames = {mode: capture(tmp, exe, images, field, False)}
                print('OFF', s.H, engine, name, lab.digest(raw), lab.digest(images), flush=True)
            save(engine, name, images, truth, frames)


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve(), sys.argv[2], int(sys.argv[3]), *sys.argv[4:])
