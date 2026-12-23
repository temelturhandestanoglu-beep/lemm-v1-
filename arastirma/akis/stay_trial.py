"""Where does the trail of an old game come from, and what does the stay mask change?

The two motion engines run over drawn scenes with known true motion (tests/motion/stay_scenes.py) on the D3D12 software
device; the frames in between are made by the unmodified XeFG library. Ground truth is never given to an engine.

  python stay_trial.py XEFG_EXE f5|ffx64 OUT scene...

raw     the guide as 2.1.17 hands it to XeFG (F5 with its own 8-frame still rule, as shipped)
stay    the same guide through the stay mask
eight   F5 only: nothing where F5's still age is 8 or more, the old rule used as a mask
true    the true motion: what XeFG makes of a perfect guide
gpu     --gpu: the ring repair as the product's own D3D12 pass (GuideRepair.h) beside its numpy model (fill)
none, still8, mark12.., soft, known   --ui: the repaired guide, and what stays put handed to XeFG as its own UI texture: found from the
        game's frames (stay_layer.py) or known from the drawing (a bound)
wide, twice, both, fine, bound   --more: the model with farther places, a second search, the two together, a last half
        texel around the choice, and the true vector wherever the search looks (what a perfect choice would give)
layer   --hud: the raw guide, and the menu's "Restore opaque HUD on generated frames" (both: with the mask as well)"""
import base64
import json
import lzma
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT/'tests/motion')]
import build
import stay_fit
import stay_layer
import stay_scenes as s

W, H = 2560, 1440
RING = '--ring' in sys.argv       # the ring around what stays put (stay_fit.py), twelve frames
HUD = '--hud' in sys.argv        # the product's still-HUD layer (LEMMY_HUD213) beside the mask, fourteen frames
GPU = '--gpu' in sys.argv        # the D3D12 pass, twelve frames
DUMP = '--dump' in sys.argv      # only the engine's own guide, printed
PICK = '--pick' in sys.argv      # the repair as it is and four ways to fill uncovered ground better, twelve frames
LESS = '--far' in sys.argv       # which farther places to believe, twelve frames
MORE = PICK or LESS or '--more' in sys.argv      # what the repair could still gain, twelve frames
UI = '--ui' in sys.argv          # what stays put as XeFG's UI texture, twelve frames
LAST = 12 if RING or GPU or MORE or UI or DUMP else 14 if HUD else s.FRAMES


def motions(exe, tmp, engine, mask, pictures):
    with (tmp/'input.bin').open('wb') as f:
        for p in pictures:
            np.dstack([p, np.full(p.shape[:2], 255, 'u1')]).tofile(f)
    for old in tmp.glob('*.bin'):
        if old.name != 'input.bin':
            old.unlink()
    done = subprocess.run([exe, tmp, str(W), str(H), str(len(pictures)), 'ffx' if engine != 'f5' else 'f5', mask],
                          text=True, capture_output=True, timeout=1500)
    if done.returncode:
        print(done.stdout[-1500:], done.stderr[-3000:], flush=True)
        raise SystemExit(f'stay_warp: {done.returncode}')
    n = len(pictures)
    read = lambda name, kind, shape: np.fromfile(tmp/name, kind).reshape(n, *shape)
    out = dict(raw=read('motion.bin', '<f2', (H, W, 2)), fixed=read('fixed.bin', '<f2', (H, W, 2)))
    if mask == 'mask':
        out['marks'] = read('marks.bin', 'u1', (H//2, W//2))
    if engine == 'f5':
        out['age'] = read('age.bin', 'u1', (H//2, W//2))
    cuts = [int(x.split('cut=')[1][0]) for x in done.stdout.splitlines() if 'cut=' in x]
    return out, cuts


def between(exe, tmp, pictures, flow, layers=None):
    """XeFG's own frames between each pair. layers: per frame, how much of each pixel is handed over as UI (0..1)."""
    (tmp/'ui.bin').unlink(missing_ok=True)
    if layers is not None:
        with (tmp/'ui.bin').open('wb') as f:
            for p, a in zip(pictures, layers):
                np.dstack([np.rint(p*a[..., None]), np.rint(255*a)]).astype('u1').tofile(f)
    for p in list(tmp.glob('rgba-*.bin'))+list(tmp.glob('buffer-*.u8')):
        p.unlink()
    with (tmp/'planes.bin').open('wb') as f:
        for p, v in zip(pictures, flow):
            np.dstack([p, np.full(p.shape[:2], 255, 'u1')]).tofile(f)
            v.astype('<f2').tofile(f)
            np.full((H, W), .5, '<f4').tofile(f)
    done = subprocess.run([exe, 'study', str(W), str(H), str(len(pictures)), '1720'], cwd=tmp, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1500)
    rows = [x for x in done.stdout.splitlines() if x.startswith('XeFG i=')]
    if done.returncode or len(rows) != len(pictures):
        print(done.stdout[-3000:], flush=True)
        raise SystemExit(f'XeFG: {done.returncode}')
    assert all('status=0 result=0 count=2 enabled=1' in r for r in rows[1:]), rows
    get = lambda i: np.fromfile(tmp/f'rgba-{i}.bin', 'u1').reshape(H, W, 4)[..., :3]
    for t, p in enumerate(pictures):
        assert np.array_equal(get(2*t), p), 'a real frame changed'
    return [get(2*t+1) for t in range(len(pictures)-1)]


def grow(mask, r):
    return cv2.dilate(mask.astype('u1'), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*r+1, 2*r+1))) > 0


def main():
    xefg, engine, out, names = Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3]).resolve(), [n for n in sys.argv[4:] if n[0] != '-']
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as root:
        tmp, run = Path(root)/'build', Path(root)/'run'
        tmp.mkdir(), run.mkdir()
        exe = build.build(tmp, portable=engine == 'ffx64', main=ROOT/'tests/motion/stay_warp.cpp',
                          defines=['STAY_WITH_FFX'])
        for name in names:
            scene = s.scene(name, W, H)
            whole = [scene.picture(t) for t in range(LAST)]
            pictures, truth, kinds = ([w[i] for w in whole] for i in range(3))
            plain, _ = motions(exe, run, engine, 'plain', pictures)
            if DUMP:
                # The engine's guide at half size, 1/16 pixel steps, through the log: the repair can then be tried anywhere.
                for t in range(LAST):
                    v = plain['raw'][t].astype('f4')
                    v = np.rint(16*(v[::2, ::2]+v[1::2, ::2]+v[::2, 1::2]+v[1::2, 1::2])/4).astype('<i2')
                    text = base64.b85encode(lzma.compress(np.diff(v, axis=1, prepend=np.int16(0)).tobytes(), preset=6)).decode()
                    for i in range(0, len(text), 16000):
                        print(f'DOK {engine} {name} {t} {i//16000} {text[i:i+16000]}', flush=True)
                continue
            masked, cuts = motions(exe, run, engine, 'mask', pictures)
            same = np.array_equal(plain['raw'], masked['raw']) and np.array_equal(plain['raw'], plain['fixed'])
            print(f'## {engine} {name}: NR\'s motion with and without the mask identical={same}, cuts {cuts}', flush=True)
            assert same
            guides = dict(raw=plain['raw'], stay=masked['fixed'], true=np.array(truth))
            if engine == 'f5':
                held = np.repeat(np.repeat(masked['age'] >= 8, 2, 1), 2, 2)
                guides['eight'] = np.where(held[..., None], np.float16(0), plain['raw'])
            if RING:
                guides.pop('eight', None)
                guides = dict(raw=guides['raw'], fit=stay_fit.repair(pictures, plain['raw']),
                              fill=stay_fit.repair(pictures, plain['raw'], True),
                              both=stay_fit.repair(pictures, masked['fixed'], True), true=guides['true'])
            if GPU:
                done, cuts2 = motions(exe, run, engine, 'repair', pictures)
                assert np.array_equal(plain['raw'], done['raw']) and cuts2 == cuts, 'NR\'s motion changed'
                model = stay_fit.repair(pictures, plain['raw'], **stay_fit.PRODUCT)
                apart = np.linalg.norm(done['fixed'].astype('f')-model, axis=-1)
                print('  D3D12 pass and numpy model: %.2f %% of the pixels within 0.1 px, %.2f %% over 2 px; changed by the pass %.2f %%'
                      % (100*(apart < .1).mean(), 100*(apart > 2).mean(), 100*(done['fixed'] != plain['raw']).any(-1).mean()), flush=True)
                guides = dict(raw=guides['raw'], first=stay_fit.repair(pictures, plain['raw'], **stay_fit.FIRST), fill=model, gpu=done['fixed'],
                              true=guides['true'])
            if MORE:
                fit = lambda **k: stay_fit.repair(pictures, plain['raw'], True, **k)
                best = dict(wide_too=True, far=(.35, 4.), steps=2., flash=True, colour=1., rings=(28, 40), pull=(3., .1), own_too=3.)
                guides = dict(raw=guides['raw'], fill=fit(), k2=fit(**best, bad=2.), k25=fit(**best, bad=2.5), s1=fit(**best, bad=2., slack=.1),
                              q4=fit(**best, bad=2., keep=4.), true=guides['true']) if PICK else dict(fill=fit(), wide=fit(wide_too=True), far35=fit(wide_too=True, far=(.35, 4.)), far25=fit(wide_too=True, far=(.25, 3.)),
                              early=fit(wide_too=True, far=(.35, 4.), steps=2.)) if LESS else dict(
                              raw=guides['raw'], fill=fit(), wide=fit(wide_too=True), twice=fit(turns=2), both=fit(wide_too=True, turns=2),
                              fine=fit(wide_too=True, turns=2, refine=(.5,)), bound=fit(truth=guides['true']), true=guides['true'])
                luma = [stay_fit.whole(p) for p in pictures]
                grid = np.meshgrid(np.arange(W, dtype='f4'), np.arange(H, dtype='f4'))
                print('  the ring of 24 px around what stays put: vector error, share over 1 px, and what it shows (luma steps)')
                for key, flow in guides.items():
                    sums = np.zeros(4)
                    for t in range(4, LAST):
                        on = np.isin(kinds[t], s.SCREEN)
                        ring = grow(on, 24) & ~grow(on, 3)
                        at = lambda v: cv2.remap(luma[t-1], grid[0]+v[..., 0], grid[1]+v[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                        a, b = np.asarray(flow[t], 'f4'), np.asarray(truth[t], 'f4')
                        px = np.linalg.norm(a-b, axis=-1)[ring]
                        sums += (px.sum(), (px > 1).sum(), np.abs(at(a)-at(b))[ring].sum(), ring.sum())
                    print(f'    {key:6s} {sums[0]/max(sums[3], 1):7.3f} px  {100*sums[1]/max(sums[3], 1):5.1f} %  {sums[2]/max(sums[3], 1):6.3f}', flush=True)
            layers = {}
            if UI:
                fixed = stay_fit.repair(pictures, plain['raw'], True)
                layers = dict(still8=stay_layer.found(pictures, 8), mark12=stay_layer.marked(pictures, masked['marks'], 12),
                              mark30=stay_layer.marked(pictures, masked['marks'], 30), soft=stay_layer.marked(pictures, masked['marks'], 8, 40))
                layers['known'] = [np.isin(k, (s.CROSS, s.TEXT)).astype('f4') for k in kinds]
                guides = dict(none=fixed, **{key: fixed for key in layers})
                for key, v in layers.items():
                    on = np.array(v[4:]) > .5
                    print(f'  {key}: handed over', {s.NAMES[k]: round(100*float(on[np.array(kinds[4:]) == k].mean()), 1)
                                                     for k in np.unique(kinds[4:])}, flush=True)
            if HUD:
                guides = dict(raw=guides['raw'], layer=guides['raw'], stay=guides['stay'], both=guides['stay'])
            row = {}
            first = 4
            for key, flow in guides.items():
                error = np.linalg.norm(flow.astype('f')-np.array(truth, 'f'), axis=-1)
                for k in np.unique(np.concatenate([np.unique(q) for q in kinds])):
                    on = np.array([q == k for q in kinds])
                    on[:first] = False
                    if on.any():
                        e = error[on]
                        row[f'{key}/{s.NAMES[k]}'] = dict(n=int(on.sum()), px=float(e.mean()), far=float((e > 1).mean()))
            print(f'motion error, pixels (mean | share over 1 px), frames {first}..{LAST-1}')
            for k in s.NAMES:
                cells = [f'{key} {row[f"{key}/{k}"]["px"]:7.3f} | {100*row[f"{key}/{k}"]["far"]:5.1f} %' for key in guides
                         if f'{key}/{k}' in row]
                if cells:
                    print(f'  {k:10s}', '   '.join(cells), flush=True)
            # Marks on what moves with the world: held places whose true motion is over a quarter of a luma texel.
            on = np.repeat(np.repeat(masked['marks'] >= 128, 2, 1), 2, 2)
            speed = np.linalg.norm(np.array(truth, 'f'), axis=-1)
            share = [[round(100*float((on[t] & (kinds[t] == k) & (speed[t] > .5)).sum()/max(1, ((kinds[t] == k) & (speed[t] > .5)).sum())), 2)
                      for t in range(LAST)] for k in (s.WORLD, s.NEAR, s.WALKER, s.WALL)]
            print('  marked % of moving world/near/walker/wall per frame', json.dumps(share), flush=True)
            print('  marked % of', {s.NAMES[k]: [round(100*float(on[t][kinds[t] == k].mean()), 1) if (kinds[t] == k).any() else -1
                                                 for t in range(LAST)] for k in s.SCREEN}, flush=True)
            half = [scene.picture(t+.5) for t in range(LAST-1)]
            print('generated frames, mean |error| in 8-bit codes: on it | the ring of 24 px around it')
            for key, flow in guides.items():
                frames = between(xefg.with_name('check-hud.exe') if HUD and key in ('layer', 'both') else xefg, run, pictures, flow, layers.get(key))
                total = {}
                for t in range(first, LAST-1):
                    e = np.abs(frames[t].astype('i2')-half[t][0]).mean(-1).astype('f4')
                    total.setdefault('all', []).append((e.sum(), e.size))
                    screen = np.zeros((H, W), bool)
                    for k in np.unique(half[t][2]):
                        m = half[t][2] == k
                        if k in s.SCREEN or k == s.WALKER:
                            it, around = grow(m, 3), grow(m, 24)
                            around &= ~it
                            screen |= grow(m, 24)
                            total.setdefault(s.NAMES[k], []).append((e[it].sum(), it.sum()))
                            total.setdefault(s.NAMES[k]+' ring', []).append((e[around].sum(), around.sum()))
                    total.setdefault('rest', []).append((e[~screen].sum(), (~screen).sum()))
                line = {k: float(sum(a for a, _ in v)/sum(b for _, b in v)) for k, v in total.items()}
                row[f'xefg/{key}'] = line
                print(f'  {key:6s}', '  '.join(f'{k} {v:.3f}' for k, v in line.items()), flush=True)
            (out/f'{engine}-{name}.json').write_text(json.dumps(row, indent=1))


if __name__ == '__main__':
    main()
