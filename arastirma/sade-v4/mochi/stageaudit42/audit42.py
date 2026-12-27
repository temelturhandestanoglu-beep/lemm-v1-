"""Read paired stage traces without launching or modifying an experiment."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np

D = Path(__file__).resolve().parent
STAGE = D.parent/'stages42'
sys.path.insert(0, str(STAGE))
import observe as obs
import stripe

LABELS = ('clean', 'event', 'history', 'input', 'both', 'answer')
ARMS = LABELS[2:]
FRAMES = tuple(range(3, 8))
MODELS = ('small', 'silver')
TAPS = (9, 3, 320, 320, 4)
CHANNELS = ['P', 'N', 'N-P']
CORE = slice(26, 295)


def require(ok, tag):
    if not ok:
        raise ValueError(tag)


def digest(path):
    require(path.is_file() and not path.is_symlink(), str(path))
    with path.open('rb') as f:
        h = sha256()
        for part in iter(lambda: f.read(262144), b''):
            h.update(part)
        return h.hexdigest()


def load(path):
    require(path.is_file() and not path.is_symlink(), str(path))
    return json.loads(path.read_text())


def check_trials(rec, second):
    require(rec['rows'] == second['rows'], 'a/b traces, frames or counters differ')
    for key in ('model', 'binary', 'protocol', 'pairs', 'weight', 'driver', 'env', 'jobs'):
        require(rec['launch'][key] == second['launch'][key], 'a/b '+key)


def trial(lab, model, suffix, controls):
    root = lab/'batch'/('trace42_'+model+'3'+suffix)
    require(root.is_dir() and not root.is_symlink(), 'trial')
    rec = load(root/'record.json')
    launch = rec['launch']
    base = controls['c']
    jobs = obs.spec('v3', '3')
    require(tuple(j[-1] for j in jobs) == LABELS, 'jobs')
    require(load(root/'launch.json') == launch and launch['model'] == model and
            launch['jobs'] == jobs and launch['protocol'] == 42 and
            launch['binary'] == load(STAGE/'build.json')['observe'] and
            launch['driver'] == base['driver'] and launch['env'] == base['env'] and
            launch['pairs'] == {'v3': {k:v for k,v in base['files'].items() if k.endswith('.spv')}} and
            [launch['weight']] == [v for k,v in base['files'].items() if k.endswith('.bin')], 'launch')
    argv = [str(lab/'stages42'/'observe'), str(root/'assets'), model]
    for method, strength, scene, key in jobs:
        argv.extend([str(root/'shaders'/method), strength, scene, str(root/(key+'.rgba'))])
    require(argv == launch['argv'] and set(rec['rows']) == set(LABELS), 'command')
    log = root/'run.log'
    require(digest(log) == rec['log_sha256'], 'log')
    blocks = obs.base.validate_log(log.read_text(), int((root/'status').read_text()), model, jobs)
    for name, (counts, _) in zip(LABELS, blocks, strict=True):
        row = rec['rows'][name]
        raw = root/(name+'.rgba')
        taps = root/(name+'.rgba.fp16')
        require(row['measurements'] == counts and row['call_frames'] == [0,0,1,2,3,4,5,6,7] and
                row['slots'] == [0,1,1,0,1,0,1,0,1] and
                row['stage_order'] == ['input','history','answer'], 'call order')
        require(taps.stat().st_size == 2*np.prod(TAPS) and digest(taps) == row['trace'] and
                raw.stat().st_size == 8*320*320*4 and digest(raw) == row['rgba_sha256'], 'raw digest')
        with raw.open('rb') as f:
            hashes = [sha256(f.read(320*320*4)).hexdigest() for i in range(8)]
        require(hashes == row['frame_sha256'], 'frame digests')
        if name in ('event','clean'):
            for key in (('c','repeat') if name == 'event' else ('twin','twin2')):
                ref = controls[key]
                require(ref['model'] == model and ref['method'] == 'v3' and ref['strength'] == 3 and
                        ref['scene'] == ('stripe' if name == 'event' else 'bare') and
                        all(ref[k] == row[k] for k in ('measurements','frame_sha256','rgba_sha256')) and
                        ref['files'] == base['files'] and ref['env'] == launch['env'] and
                        ref['driver'] == launch['driver'], 'isolated '+key)
            isolated = lab/'large'/('wave-'+launch['driver'][:16])/(model+'-v3-'+('c' if name=='event' else 'twin'))/'record.json'
            require(row['isolated_record'] == digest(isolated) and
                    load(isolated) == controls['c' if name=='event' else 'twin'], 'isolated record')
    return root, rec


def read_arm(root, key):
    raw = np.memmap(root/(key+'.rgba'), np.uint8, 'r', shape=(8,320,320,4))
    require((raw[...,3] == 255).all(), 'alpha')
    taps = np.memmap(root/(key+'.rgba.fp16'), '<f2', 'r', shape=TAPS)
    return raw[...,:3], taps


def validate_patch(streams):
    event, ref = streams['event']
    clean = streams['clean'][1]
    for label, (_, x) in streams.items():
        for j in range(9):
            require(np.isfinite(x[j]).all() and bool(x[j,1].any()) == (j >= 2), label+' plane')
    for name, fields in [('history',(1,)), ('input',(0,)), ('both',(0,1)), ('answer',(2,))]:
        screen, x = streams[name]
        require(np.array_equal(screen[:3], event[:3]) and
                np.array_equal(x[:4].view('<u2'), ref[:4].view('<u2')), 'pre intervention '+name)
        for plane in range(3 if name == 'answer' else 2):
            expected = ref[4,plane].copy()
            if plane in fields:
                expected[21:300,48:56] = clean[4,plane,21:300,48:56]
            require(np.array_equal(x[4,plane].view('<u2'), expected.view('<u2')), name+' area')


def masks(t):
    require(t in FRAMES, 'frame')
    y, x = np.ogrid[:320,:320]
    a = 32+8*t
    band = (21 <= y) & (y < 300)
    fixed = band & (48 <= x) & (x < 56)
    stripe_now = band & (a <= x) & (x < a+24)
    swept = band & (32 <= x) & (x < a)
    eventual = band & (a+24 <= x) & (x < 112)
    # Mutually exclusive areas, including both end caps and the whole frame.
    return dict(fixed=fixed, earlier=swept & (x<48), later=swept & (x>=56),
                trailing8=stripe_now & (x<a+8), mid8=stripe_now & (x>=a+8) & (x<a+16),
                leading8=stripe_now & (x>=a+16), pending=eventual,
                never=~(swept | stripe_now | eventual))


def side_effects(regions, d, n_change):
    """Event as baseline. A moving object has no clean, stripe-free twin of itself."""
    y = np.abs(d).max(-1)
    levels = np.abs(d).sum(-1)
    groups = {}
    for name, region in regions.items():
        groups[name] = dict(n=int(region.sum()), changed=int(((y>0)&region).sum()),
                            rgb_sum=int(levels[region].sum()),
                            n_changed=int((n_change & region).sum()),
                            screen_without_n=int(((y>0) & ~n_change & region).sum()),
                            n_without_screen=int((n_change & (y==0) & region).sum()))
    outside = ~regions['fixed']
    peak = np.where(outside, y, 0)
    pos = np.unravel_index(int(np.argmax(peak)), peak.shape)
    witness = None
    if peak[pos] > 0:
        witness = dict(y=int(pos[0]), x=int(pos[1]), delta=d[pos].tolist())
    return dict(groups=groups, outside_peak=witness)


def affinity(x, y):
    """Uncentered inner product, normalized by energy. A zero norm is undefined."""
    x2 = float(np.sum(x*x))
    y2 = float(np.sum(y*y))
    dot = float(np.sum(x*y))
    return dict(cosine=None if x2*y2 == 0. else dot/(x2*y2)**.5,
                slope=None if x2 == 0. else dot/x2, sum_xy=dot, sum_xx=x2, sum_yy=y2)


def relation(p, n, y):
    p, n, y = [v.astype('f8') for v in (p, n, y)]
    bins = (np.any(p != 0, -1)*4 + np.any(n != 0, -1)*2 + np.any(y != 0, -1)).ravel()
    return dict(pny=np.bincount(bins, minlength=8).tolist(),
                **{k:affinity(v,y) for k,v in zip(CHANNELS, (p,n,n-p))},
                p_vs_n=affinity(p,n))


def projected(error, x):
    rgb = stripe.STRIPE - stripe.wall(np.arange(x,x+8)[None,:],np.arange(CORE.start,CORE.stop)[:,None])
    return (error*rgb).sum(-1)/np.sqrt((rgb*rgb).sum(-1))


def directional(err, start):
    along = np.stack([projected(v, x) for v,x in zip(err,start,strict=True)])
    # Keep the moving contrast axis fixed in time for changes and zero crossings.
    local = along
    along = projected(err, start[0])
    path = np.diff(along, axis=0)
    cross = along[:-1]*along[1:] < 0.
    changes = np.abs(path)
    reversals = np.minimum(np.abs(along[:-1]),np.abs(along[1:]))*cross
    return dict(mean_signed=local.mean((1,2)).tolist(), mean_abs=np.abs(local).mean((1,2)).tolist(),
                anchor_signed=along.mean((1,2)).tolist(),
                change=changes.mean((1,2)).tolist(), reverse_cross=cross.sum((1,2)).tolist(),
                reverse_mass=reversals.mean((1,2)).tolist(),
                clipped_by_cancellation=float((np.abs(along).sum(0)-np.abs(along.sum(0))).mean()),
                nonzero_frames_hist=np.bincount(np.any(err!=0,-1).sum(0).ravel(),minlength=6).tolist())


def track(streams, key, ref, starts):
    """Same address for the wall. On the stripe, same offset from trailing edge."""
    p, n, y = [], [], []
    for t, x in zip(FRAMES, starts, strict=True):
        r = np.s_[CORE,x:x+8,:3]
        a, z = streams[key]
        b, v = streams[ref]
        y.append(a[t][r].astype('i2')-b[t][r])
        for parts, plane in ((p,0),(n,2)):
            parts.append((z[t+1,plane][r].astype('f8')-v[t+1,plane][r])*255.)
    p, n, y = map(np.stack,(p,n,y))
    return dict(direction=directional(y, starts),
                frames=[relation(*s) for s in zip(p,n,y,strict=True)],
                after=relation(p[1:], n[1:], y[1:]),
                delayed_n=affinity(n[:-1],y[1:].astype('f8')))


def audit(streams):
    fixed = (48,)*5
    moving = tuple(32+8*t for t in FRAMES)
    tracks = {'event':dict(wall_vs_clean=track(streams,'event','clean',fixed))}
    for name in ARMS:
        tracks[name] = dict(wall_vs_clean=track(streams,name,'clean',fixed),
                            wall_effect=track(streams,name,'event',fixed),
                            stripe_effect=track(streams,name,'event',moving))
    frames = []
    for t in FRAMES:
        dy = {k:streams[k][0][t].astype('i2')-streams['event'][0][t] for k in ARMS}
        # Mixed difference. This is not a fifth measurement or a fourth causal input.
        mixed = dy['both'] - dy['input'] - dy['history']
        n0 = streams['event'][1][t+1,2,:,:,:3]
        regions = masks(t)
        mixed_sum = np.abs(mixed).sum(-1)
        interaction = {k:int(mixed_sum[region].sum()) for k,region in regions.items()}
        rows = {}
        for name in ARMS:
            n = streams[name][1][t+1,2,:,:,:3]
            rows[name] = side_effects(regions,dy[name],np.any(n != n0,axis=-1))
        frames.append(dict(frame=t, slot=t%2, mixed_y_abs=interaction, effects=rows))
    return dict(tracks=tracks, frames=frames)


def bind_stage(score, records):
    require(score['program'] == digest(STAGE/'score.py') and
            score['verifier'] == digest(STAGE/'observe.py'), 'stage program changed')
    require(score['intervention_frame'] == 3 and score['intervention_area'] == [48,21,56,300] and
            score['trials'] == records and len(records) == 2, 'missing or changed stage pair')
    require([r['frame'] for r in score['opening_rows']] == list(range(1,8)), 'partial stage report')
    check_trials(*records)


def condense(stats):
    summary = {}
    for name in ARMS:
        rows = stats['tracks'][name]
        changes = [f['effects'][name]['groups'] for f in stats['frames']]
        summary[name] = {
            'wall_signed':rows['wall_vs_clean']['direction']['mean_signed'],
            'wall_effect_abs':rows['wall_effect']['direction']['mean_abs'],
            'moving8_effect_abs':rows['stripe_effect']['direction']['mean_abs'],
            'outside_changes':[sum(v['changed'] for k,v in g.items() if k != 'fixed') for g in changes],
            'never_changes':[g['never']['changed'] for g in changes],
            'wall_pny_after':rows['wall_effect']['after']['pny'],
            'stripe_pny_after':rows['stripe_effect']['after']['pny']}
    return summary


def analyse(lab, model, preview=False):
    require(model in MODELS and (not preview or model == 'small'), 'model')
    control_file = D.parent/'evidence'/'real'/(model+'-3-v3.json')
    controls = load(control_file)
    upstream = STAGE/(model+'-3-v3.json')
    score = None if preview else load(upstream)
    trials = [trial(lab, model, label, controls) for label in ('a' if preview else 'ab')]
    if not preview:
        bind_stage(score, [r for _,r in trials])
    root = trials[0][0]
    streams = {name:read_arm(root,name) for name in LABELS}
    validate_patch(streams)
    stats = audit(streams)
    summary = condense(stats)
    if preview:
        return dict(status='SINGLE_SMALL_A_PREVIEW_ONLY', summary=summary)
    return dict(upstream_sha256=digest(upstream), control_sha256=digest(control_file),
                records_sha256=[digest(path/'record.json') for path,_ in trials],
                summary=summary, **stats)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('lab', type=Path)
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument('--preview-small', action='store_true')
    flags.add_argument('--save', action='store_true')
    flags.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    lab = args.lab.resolve()
    if args.preview_small:
        print(json.dumps(analyse(lab,'small',True), allow_nan=False))
        return
    for model in MODELS:
        require((STAGE/(model+'-3-v3.json')).is_file(), model+' stage score not ready')
    files = [Path(__file__).resolve(), D/'test_audit42.py', STAGE/'build.json', STAGE/'taps.inc',
             STAGE/'observe.py', STAGE/'score.py', D.parent/'stripe.py', D.parent/'batch'/'batch.py']
    report = dict(sources={p.name:digest(p) for p in files}, frames=list(FRAMES),
                  fixed_x=[48,55], moving_x0=[32+8*t for t in FRAMES], track_y=[26,294],
                  models={model:analyse(lab, model) for model in MODELS})
    path = D/'audit42.json'
    serialized = json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+'\n'
    if args.save:
        with path.open('x') as out:
            out.write(serialized)
    if args.verify:
        require(path.read_text() == serialized, 'audit changed')
    print(json.dumps({k:v['summary'] for k,v in report['models'].items()}, allow_nan=False, indent=2))


if __name__ == '__main__':
    main()
