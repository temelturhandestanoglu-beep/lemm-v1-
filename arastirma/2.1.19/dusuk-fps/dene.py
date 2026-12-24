"""What goes wrong in an old game at 4K with 30 real frames, and what helps: the motion handed to XeFG, or XeFG itself?

  python dene.py XEFG_EXE OUT NAME:FAST ...        (NAME: turn, walk, run; FAST: pixels a frame, see sahne.py)

The pictures are drawn (sahne.py) and their true motion is known; no engine ever sees it. The product's two motion engines
and its guide repair run on the D3D12 software device, and the unmodified XeFG library makes the frames in between, told
that a real frame lasts 33.3 ms. Neither a game nor a graphics card: no frame rate is measured here.

ffx, f5            the guide as the product hands it to XeFG
ffx2               FidelityFX over the picture at half size, its vectors doubled
.. on              the same guide through the product's repair (LegacyFlowRepair)
.. uzak            through the repair with farther places to ask, as far as things go at 4K with 30 frames
zero, true         no motion at all; the true motion: what XeFG makes of a perfect guide
.. z               with the true distances as the depth buffer (else flat, as in a game whose depth is not caught)"""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from tempfile import TemporaryDirectory

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE)]
import build
import sahne as s
import sahne_sinav as exam

W, H = 3840, 2160
N, FIRST = s.FRAMES, 3            # frames, and the first one counted (the engines keep a history)
ONLY = os.environ.get('YALNIZ', '').split()
EXAM = ('true', 'ffx', 'f5', 'ffx_on', 'f5_on')      # (the exam set, ON-KAYIT.md: these five alone)


def farther(text):
    """The repair with more places: up to 312 pixels away where nothing nearer fits (it asks up to 104 now)."""
    near = 'int2(52, 0), int2(-52, 0), int2(0, 52), int2(0, -52), int2(36, 36), int2(36, -36), int2(-36, 36), int2(-36, -36) };'
    ring = lambda d: ', '.join(f'int2({x}, {y})' for x, y in ((d, 0), (-d, 0), (0, d), (0, -d), *((a*round(.7*d), b*round(.7*d)) for a in (1, -1) for b in (1, -1))))
    assert text.count(near) == 1 and text.count('WAYS[32]') == 1 and text.count('k < 32u') == 1
    text = text.replace(near, near[:-3]+', '+ring(84)+', '+ring(120)+', '+ring(156)+' };').replace('WAYS[32]', 'WAYS[56]').replace('k < 32u', 'k < 56u')
    near = 'int2(40, 0), int2(-40, 0), int2(0, 40), int2(0, -40), int2(28, 28), int2(28, -28), int2(-28, 28), int2(-28, -28) };'
    assert text.count(near) == 1 and text.count('WAYS[36]') == 1 and text.count('k < 36u') == 1
    return text.replace(near, near[:-3]+', '+ring(60)+', '+ring(84)+', '+ring(116)+', '+ring(156)+' };').replace('WAYS[36]', 'WAYS[68]').replace('k < 36u', 'k < 68u')


def motions(exe, tmp, engine, pictures, repair=False, given=None):
    h, w = pictures[0].shape[:2]
    with (tmp/'input.bin').open('wb') as f:
        for p in pictures:
            np.dstack([p, np.full(p.shape[:2], 255, 'u1')]).tofile(f)
    if given is not None:
        with (tmp/'given.bin').open('wb') as f:
            for v in given:
                v.astype('<f2').tofile(f)
    done = subprocess.run([exe, tmp, str(w), str(h), str(len(pictures)), engine, 'repair' if repair else 'plain'], text=True,
                          capture_output=True, timeout=3000)
    if done.returncode:
        print(done.stdout[-1500:], done.stderr[-3000:], flush=True)
        raise SystemExit(f'rig: {done.returncode}')
    out = np.fromfile(tmp/('fixed.bin' if repair else 'motion.bin'), '<f2').reshape(len(pictures), h, w, 2)
    return out, [int(x.split('cut=')[1][0]) for x in done.stdout.splitlines() if 'cut=' in x]


def between(exe, tmp, pictures, flow, depth):
    for p in list(tmp.glob('rgba-*.bin'))+list(tmp.glob('buffer-*.u8')):
        p.unlink()
    with (tmp/'planes.bin').open('wb') as f:
        for i, (p, v) in enumerate(zip(pictures, flow)):
            np.dstack([p, np.full(p.shape[:2], 255, 'u1')]).tofile(f)
            v.astype('<f2').tofile(f)
            (np.full((H, W), .5, '<f4') if depth is None else depth[i].astype('<f4')).tofile(f)
    done = subprocess.run([exe, 'study', str(W), str(H), str(len(pictures)), '1920'], cwd=tmp, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, timeout=5000, env=dict(os.environ, XEFG_FRAME_MS='33.33'))
    rows = [x for x in done.stdout.splitlines() if x.startswith('XeFG i=')]
    if done.returncode or len(rows) != len(pictures):
        print(done.stdout[-3000:], flush=True)
        raise SystemExit(f'XeFG: {done.returncode}')
    assert all('status=0 result=0 count=2 enabled=1' in r for r in rows[1:]), rows
    get = lambda i: np.fromfile(tmp/f'rgba-{i}.bin', 'u1').reshape(H, W, 4)[..., :3]
    assert np.array_equal(get(2), pictures[1]), 'a real frame changed'
    return [get(2*t+1) for t in range(len(pictures)-1)]


def grow(mask, r):
    return cv2.dilate(mask.astype('u1'), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*r+1, 2*r+1))) > 0


def seen(kind, other, way):
    """Where what a pixel of `kind` shows is also in the picture `other`, at the pixel moved by `way`."""
    x, y = np.meshgrid(np.arange(W, dtype='f4'), np.arange(H, dtype='f4'))
    return cv2.remap(other, x+way[..., 0], y+way[..., 1], cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=99) == kind


def main():
    xefg, out, names = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3:]
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as root:
        tmp, run = Path(root)/'build', Path(root)/'run'
        tmp.mkdir(), run.mkdir()
        exe, again = build.build(tmp, portable=True, main=HERE/'rig.cpp', defines=['STAY_WITH_FFX'])
        (tmp/'uzak.h').write_text(farther((ROOT/'OptiScaler/dlssnr/amd/GuideRepair.h').read_text(encoding='utf-8-sig')), encoding='utf-8')
        rig = (HERE/'rig.cpp').read_text(encoding='utf-8')
        (HERE/'rig_uzak.cpp').write_text('#define REPAIR_HEADER "uzak.h"\n'+rig, encoding='utf-8')
        far = again(HERE/'rig_uzak.cpp')
        for name in names:
            t0 = time.time()
            what, fast = name.split(':')
            sat = what in exam.SCENES
            scene = (exam if sat else s).scene(what, W, H, float(fast))
            whole = [scene.picture(t) for t in range(N)]
            pictures, truth, kinds = ([w[i] for w in whole] for i in range(3))
            half = [scene.picture(t+.5) for t in range(N-1)]
            depth = [np.array(s.DEPTH, 'f4')[k] for k in kinds]
            print(f'## {name}: drawn in {time.time()-t0:.0f} s; the street moves', [round(float(np.linalg.norm(truth[t][H//4, W//2]))) for t in range(N)], 'pixels', flush=True)
            guides, cuts = dict(true=np.array(truth, 'f2')), {}
            guides['ffx'], cuts['ffx'] = motions(exe, run, 'ffx', pictures)
            if not sat:
                small, cuts['ffx2'] = motions(exe, run, 'ffx', [cv2.resize(p, (W//2, H//2), interpolation=cv2.INTER_AREA) for p in pictures])
                guides['ffx2'] = np.array([2*cv2.resize(v.astype('f4'), (W, H), interpolation=cv2.INTER_LINEAR) for v in small], 'f2')
            guides['f5'], cuts['f5'] = motions(exe, run, 'f5', pictures)
            for key in ('ffx', 'f5') if sat else ('ffx', 'ffx2', 'f5'):
                guides[key+' on'], _ = motions(exe, run, 'given', pictures, True, guides[key])
                if not sat:
                    guides[key+' uzak'], _ = motions(far, run, 'given', pictures, True, guides[key])
            if not sat:
                guides['zero'] = np.zeros_like(guides['true'])
            print(f'  guides after {time.time()-t0:.0f} s; scene cuts found:', cuts, flush=True)
            # What stands in this frame and stood in the one before, and what has just been uncovered.
            old = [None]+[seen(kinds[t], kinds[t-1], truth[t]) for t in range(1, N)]
            row = dict(cuts=cuts)
            print('  vector error in pixels: mean, share over 2, over 16 | the same on ground just uncovered (%.1f %% of the picture)'
                  % (100*np.mean([(~old[t]).mean() for t in range(FIRST, N)])))
            for key, flow in guides.items():
                a, b = [], []
                for t in range(FIRST, N):
                    e = np.linalg.norm(flow[t].astype('f4')-truth[t], axis=-1)
                    a.append(e[old[t]][::7]), b.append(e[~old[t]])
                a, b = np.concatenate(a), np.concatenate(b)
                line = [float(q) for v in (a, b) for q in (v.mean(), 100*(v > 2).mean(), 100*(v > 16).mean())]
                row['vector/'+key] = line
                print('    %-10s %7.2f  %5.1f %%  %5.1f %%  |  %7.2f  %5.1f %%  %5.1f %%' % (key, *line), flush=True)
            # Regions of the picture half a frame later.
            region = []
            for t in range(N-1):
                k = half[t][2]
                way = np.zeros((H, W, 2), 'f4')
                for q in np.unique(k):
                    on = kinds[t+1] == q
                    way[k == q] = truth[t+1][on].mean(0) if on.any() else 0
                if what in ('walk', 'oda'):                           # (their ground does not move as one piece)
                    way[k == s.WORLD] = truth[t+1][k == s.WORLD]
                both = seen(k, kinds[t], .5*way) & seen(k, kinds[t+1], -.5*way)
                still = np.isin(k, s.SCREEN)
                region.append(dict(all=np.ones_like(both), hidden=~both, ring=grow(still, 36) & ~grow(still, 4)))
            print('  frames in between, mean |error| in codes and the share of pixels over 24 codes: whole picture | seen in one of the two frames only | 36 px around what stands still', flush=True)
            runs = [(key, None) for key in ('true', 'ffx', 'f5', 'ffx on', 'f5 on', 'ffx uzak', 'f5 uzak', 'ffx2', 'ffx2 on', 'ffx2 uzak', 'zero')]+[('true', depth), ('ffx on', depth), ('f5 on', depth)]
            for key, z in runs:
                label = key+(' z' if z is not None else '')
                if (sat and label.replace(' ', '_') not in EXAM) or (ONLY and label.replace(' ', '_') not in ONLY):
                    continue
                t1 = time.time()
                frames = between(xefg, run, pictures, guides[key], z)
                sums = {q: np.zeros(3) for q in region[0]}
                each = []
                for t in range(FIRST-1, N-1):
                    e = np.abs(frames[t].astype('i2')-half[t][0]).mean(-1)
                    each.append(round(float(e.mean()), 2))
                    for q, m in region[t].items():
                        sums[q] += (e[m].sum(), (e[m] > 24).sum(), m.sum())
                line = [float(v) for q in ('all', 'hidden', 'ring') for v in (sums[q][0]/max(sums[q][2], 1), 100*sums[q][1]/max(sums[q][2], 1))]
                row['xefg/'+label] = dict(line=line, each=each)
                print('    %-10s %6.3f  %5.2f %%  |  %6.2f  %5.1f %%  |  %6.2f  %5.1f %%   %s  (%.0f s)' % (label, *line, each, time.time()-t1), flush=True)
                if key in ('ffx', 'true', 'ffx on') and z is None:
                    t = N-4
                    cv2.imwrite(str(out/f'{what}-{fast}-{label.replace(" ", "_")}.jpg'), cv2.resize(frames[t][..., ::-1], (1920, 1080), interpolation=cv2.INTER_AREA), [1, 88])
            (out/f'{what}-{fast}.json').write_text(json.dumps(row, indent=1))


if __name__ == '__main__':
    main()
