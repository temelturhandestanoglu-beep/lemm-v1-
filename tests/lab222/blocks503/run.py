"""Post-NR replay. Reports logical reads and image differences, never game FPS."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from scenes import scenes, clean
from shader import make, memory, exact
from oracle import simulate

STEPS = (1, 2, 4)


def require(ok, text):
    if not ok:
        raise RuntimeError(text)


def dump(path, w, h, n, sequence):
    count = 0
    with path.open('wb') as stream:
        stream.write(struct.pack('<III', w, h, n))
        for active, reverse, src, nr, mv, z, *_ in sequence:
            require(count or not active, 'uninitialized history')
            stream.write(struct.pack('<II', active, reverse))
            for tex, dims, fmt in ((src,(4,),'<f2'), (nr,(4,),'<f2'), (mv,(2,),'<f2'), (z,(),'<f4')):
                require(tex.shape == (h,w)+dims and tex.dtype == fmt, 'input shape or format')
                tex.tofile(stream)
            count += 1
    require(count == n, 'wrong number of frames')


def dispatch(exe, temp, step, hardware=False, lossless=False):
    hlsl, pixels = temp/'shader.hlsl', temp/'result.bin'
    hlsl.write_text(exact(step) if lossless else make(step), encoding='utf8')
    pixels.unlink(missing_ok=True)
    cmd = [str(exe), str(hlsl), str(temp/'in.bin'), str(pixels), str(1 if lossless else step)]
    if hardware:
        cmd.append('hardware')
    result = subprocess.run(cmd, timeout=150, stdout=subprocess.PIPE, text=True,
                            errors='replace', check=True)
    require(' complete' in result.stdout and pixels.exists(), 'replay missing')
    require('mode='+('hardware' if hardware else 'WARP') in result.stdout, 'unexpected device')
    return pixels, result.stdout


def n(mask):
    return int(np.count_nonzero(mask))


def changed(a,b):
    return (a[..., :3].view(np.uint16) != b[..., :3].view(np.uint16)).any(axis=-1)


def measure(frames, images, name):
    src, answer, truth, control = [np.stack([f[i] for f in frames]) for i in (2,3,6,7)]
    first = np.array([not f[0] for f in frames])
    goal = clean(src).astype(np.float32)[..., :3]
    require(not (truth & control).any() and not truth[first].any(), 'bad labels')
    require(np.array_equal(goal[control], answer[control, :3]), 'ghost in control')
    result = {'pixels': truth.size, 'new': n(truth), 'control': n(control), 'frames': len(frames)}
    baseline = changed(images[1], answer)
    for k in STEPS:
        out = images[k]
        require(np.isfinite(out).all() and out.shape == answer.shape, 'bad output')
        require(np.array_equal(out[...,3], answer[...,3]), 'alpha changed')
        require(np.array_equal(out[first], answer[first]), 'cut or first frame changed')
        applied = changed(out, answer)
        if name=='aligned':
            require(n(truth)==1344 and n(applied & truth)==1344, 'positive control failed')
        if name=='wall_flash':
            require(not applied.any(), 'empty scene changed')
        err = np.abs(out[..., :3].astype(np.float32)-goal)
        diff = changed(out, images[1])
        result[k] = dict(hit=n(truth & applied), control_touched=n(control & applied),
            changed=n(diff), missed_vs_1=n(truth & baseline & ~applied),
            additional=n(~baseline & applied), corrected=n(applied),
            new_abs=float(err[truth].sum(dtype=np.float64)), control_abs=float(err[control].sum(dtype=np.float64)),
            max_delta=float(np.max(np.abs(out.astype(np.float32)-images[1].astype(np.float32)))),
            sha256=hashlib.sha256(out.tobytes()).hexdigest())
    return result


def summary(rows):
    totals = {key:sum(row[key] for row in rows.values()) for key in ('new','control','frames','pixels')}
    for k in STEPS:
        fields = ('hit','control_touched','changed','missed_vs_1','additional','corrected','new_abs','control_abs')
        r = {key:sum(row[k][key] for row in rows.values()) for key in fields}
        r['new_mae'] = r['new_abs']/(3*totals['new'])
        r['worse'] = [name for name,v in rows.items() if v[k]['new_abs']>v[1]['new_abs']]
        r['more_control'] = [name for name,v in rows.items() if v[k]['control_abs']>v[1]['control_abs']]
        totals[k]=r
    return totals


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dx12', type=Path, help='WARP binary. Default uses the NumPy model only.')
    parser.add_argument('--output', type=Path)
    args=parser.parse_args()
    rows = {}
    mode = 'WARP' if args.dx12 else 'NumPy'
    device = ''
    mismatches = []
    exact_count = 0
    stats = {k:{} for k in STEPS}
    with tempfile.TemporaryDirectory() as work:
        temp = Path(work)
        for name,frames in scenes():
            images = {}
            h,w = frames[0][2].shape[:2]
            dump(temp/'in.bin',w,h,len(frames),frames)
            for k in STEPS:
                expected=simulate(frames,k,stats[k],truncate=bool(args.dx12))
                if args.dx12:
                    path, log = dispatch(args.dx12.resolve(),temp,k)
                    info = next(x for x in log.splitlines() if x.startswith('device='))
                    if not device:
                        print(info)
                        device=info
                    require(info==device,'different device in replay')
                    images[k]=np.fromfile(path, dtype='<f2').reshape((len(frames),h,w,4))
                    delta = images[k]!=expected
                    nearest = simulate(frames,k)
                    if delta.any() or name=='aligned':
                        idx = tuple(np.argwhere(delta)[0]) if delta.any() else (0,0,0,0)
                        print('DIAG',name,k,'truncate',n(delta),'nearest',n(images[k]!=nearest),
                              'first',list(map(int,idx)),float(expected[idx]),float(images[k][idx]),
                              'peak',float(np.max(abs(images[k].astype('f4')-expected))),flush=True)
                    if delta.any():
                        mismatches.append((name,k))
                    if k>1:
                        path, _ = dispatch(args.dx12.resolve(),temp,k,lossless=True)
                        full = np.fromfile(path, dtype='<f2').reshape(images[1].shape)
                        require(np.array_equal(full.view('u2'),images[1].view('u2')),f'{name}/{k} lossless mismatch')
                        exact_count += len(frames)
                else:
                    images[k]=expected
                written = len(frames)*((w+k-1)//k)*((h+k-1)//k)
                stats[k]['guide_writes'] = stats[k].get('guide_writes',0)+written
            row = rows[name] = measure(frames, images, name)
            print(name, row['new'], [(k,row[k]['hit'],row[k]['control_touched'],row[k]['changed'],
                                      round(row[k]['new_abs'],5)) for k in STEPS],flush=True)
    totals = summary(rows)
    require(len(rows)==15 and totals['new']==26899 and totals['frames']==120 and
            totals['control']==663880, 'fixture mismatch')
    for k in STEPS:
        stats[k]['logical_bytes']=8*(2*totals['pixels']+sum(stats[k].values()))
    if args.dx12:
        require(exact_count==240, 'missing exact variants')
    result = dict(mode=mode, device=device, fp16='toward zero' if args.dx12 else 'nearest even',
                  exact_frames=exact_count, rows=rows, totals=totals, logical_counts=stats,
                  sha256={k:hashlib.sha256(make(k).encode()).hexdigest() for k in STEPS},
                  exact_sha256={k:hashlib.sha256(exact(k).encode()).hexdigest() for k in (2,4)},
                  nominal_bytes={h:[memory(w,h,k) for k in STEPS] for w,h in [(2560,1440),(3840,2160)]})
    print('TOTAL',mode,json.dumps(totals))
    print('LOGICAL',stats)
    print('EXACT frames', exact_count, flush=True)
    require(not mismatches, f'Oracle mismatches {mismatches}')
    if args.output:
        args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
