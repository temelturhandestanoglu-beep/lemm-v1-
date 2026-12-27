"""Read-only comparison of matched RGB8 scene captures against repeated V3."""
import argparse
import filecmp
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import scene_series as series
from scene_series import g, sc
from scenes import NAMES, sha, read, SHAPE
from scene_score import require

E = HERE.parent/'evidence'
CORE = np.s_[2:-2, 2:-2]
ZONES = ('all', 'black', 'shadow', 'rich', 'neutral', 'edge')
TIMES = tuple(range(3,10))


def luma(rgb):
    r, g_, b = rgb.astype('i4').transpose(2,0,1)
    return r*2126 + g_*7152 + b*722


def box5(values):
    # Separable valid convolution. No padding, no samples outside a frame.
    a = values.astype('i8',copy=False)
    b = sum(a[i:i+a.shape[0]-4] for i in range(5))
    return sum(b[:,i:i+b.shape[1]-4] for i in range(5))


def contrast(y):
    a = y.astype('i8')
    return np.sqrt(25*box5(a*a)-box5(a)**2) / 250000.


def spans(y):
    return (y[2:-2,1:-3]-y[2:-2,3:-1],
            y[1:-3,2:-2]-y[3:-1,2:-2])


def dominant(y):
    dx, dy = spans(y)
    horizontal = np.abs(dx) >= np.abs(dy)
    return horizontal, np.where(horizontal, dx, dy)


def clipped_edges(y, axis):
    left = np.where(axis, y[2:-2,1:-3], y[1:-3,2:-2])
    right = np.where(axis, y[2:-2,3:-1], y[3:-1,2:-2])
    # Center more than one code beyond both same-axis samples.
    return np.maximum(y[CORE]-np.maximum(left,right),np.minimum(left,right)-y[CORE]) > 10000


def opponent(rgb):
    # Orthonormal basis perpendicular to neutral grey, in code units.
    r, g_, b = rgb.transpose(2,0,1)
    return (2.*r-g_-b)/np.sqrt(6.), (g_-b)/np.sqrt(2.)


def zones(x, yx, span):
    spread = x.max(-1)-x.min(-1)
    return dict(all=np.ones(spread.shape, bool), black=yx<160000,
                shadow=(yx>=160000)&(yx<640000), rich=spread>=24, neutral=spread<=4,
                edge=np.abs(span)>=240000)


def sq(x):
    return np.sum(x*x, axis=-1, dtype='i4')


def sum_mask(values, mask):
    return float(np.sum(values, where=mask, dtype='f8'))


def totals(frame, control, candidate):
    require(frame.shape == control.shape == candidate.shape and frame.ndim == 3 and
            frame.shape[-1] == 3 and min(frame.shape[:2]) >= 5 and
            all(q.dtype == np.uint8 for q in (frame,control,candidate)), 'RGB8 shape')
    lx, lv, ly = map(luma,(frame,control,candidate))
    x, v, y = [a[CORE].astype('i4') for a in (frame,control,candidate)]
    horizontal, span = dominant(lx)
    masks = zones(x,lx[CORE],span)
    ref, out = v-x, y-x
    vf, yf = sq(ref), sq(out)
    cross = np.sum(ref*out, axis=-1, dtype='i4')
    # V3-zero pixels never enter the aligned energy denominator.
    active = vf>0
    loss = np.maximum(vf-cross,0)
    gain = np.maximum(cross-vf,0)
    rows = {}
    for key, m in masks.items():
        rows[key] = dict(n=int(m.sum()), active=int((active&m).sum()),
                         ref_sq=sum_mask(vf,m), test_sq=sum_mask(yf,m), dot=sum_mask(cross,m),
                         retreat=sum_mask(loss,m), excess=sum_mask(gain,m),
                         under_half=int((m & (4*yf < vf)).sum()),
                         opposite=int((m & (cross<0)).sum()),
                         erased=int((m & active & (yf==0)).sum()),
                         novel=int((m & ~active & (yf>0)).sum()),
                         extra_clip=int((m & ((y==255)|(y==0)).any(-1) &
                                         ~((v==255)|(v==0)).any(-1)).sum()))
    y0, yv, yy = (a[CORE]/10000. for a in (lx,lv,ly))
    std0, stdv, stdy = map(contrast,(lx,lv,ly))
    for key in ('all','black','shadow','edge'):
        m = masks[key]
        rows[key].update(
            source_level=sum_mask(y0,m), v3_level=sum_mask(yv,m), level=sum_mask(yy,m),
            source_contrast=sum_mask(std0,m), v3_contrast=sum_mask(stdv,m), contrast=sum_mask(stdy,m),
            contrast_drop=sum_mask(np.maximum(stdv-stdy,0),m),
            contrast_gain=sum_mask(np.maximum(stdy-stdv,0),m),
            new_black=int((m & (yy<1) & (yv>=1)).sum()),
            lifted_black=int((m & (yv<1) & (yy>=1)).sum()))
    # Compare the component along the input hue and the perpendicular component.
    ax, bx = opponent(x)
    av, bv = opponent(v)
    ay, by = opponent(y)
    cx = np.hypot(ax,bx)
    cv = np.hypot(av,bv)
    cy = np.hypot(ay,by)
    for key in ('rich','neutral'):
        m = masks[key]
        rows[key].update(source_chroma=sum_mask(cx,m), v3_chroma=sum_mask(cv,m), chroma=sum_mask(cy,m),
                         chroma_gain=sum_mask(np.maximum(cy-cv,0),m),
                         chroma_drop=sum_mask(np.maximum(cv-cy,0),m))
    m = masks['rich']
    scale = np.where(m,cx,1.)
    rows['rich'].update(aligned_delta=sum_mask((ax*(ay-av)+bx*(by-bv))/scale,m),
                        v3_offaxis=sum_mask(np.abs(ax*bv-bx*av)/scale,m),
                        offaxis=sum_mask(np.abs(ax*by-bx*ay)/scale,m),
                        new_flip=int((m & ((ax*ay+bx*by)<0) & ((ax*av+bx*bv)>=0)).sum()))
    m = masks['edge']
    dv = np.where(horizontal,*spans(lv))*np.sign(span)
    dy = np.where(horizontal,*spans(ly))*np.sign(span)
    rows['edge'].update(source_span=sum_mask(np.abs(span)/10000.,m),
                        v3_span=sum_mask(dv/10000.,m), span=sum_mask(dy/10000.,m),
                        new_reverse=int((m & (dv>0) & (dy<=0)).sum()),
                        new_extremum=int((m & clipped_edges(ly,horizontal) &
                                          ~clipped_edges(lv,horizontal) &
                                          ~clipped_edges(lx,horizontal)).sum()))
    return rows


def collect(groups):
    return {key:{field:sum(row[key][field] for row in groups) for field in groups[0][key]}
            for key in ZONES}


def summary(row):
    n = row['n']
    a, b, d = row['ref_sq'], row['test_sq'], row['dot']
    require(a-d == row['retreat']-row['excess'], 'decomposition')
    # These are sums of integer RGB8 products. Form the Gram determinant as
    # an integer so identical high-energy captures have exactly zero residue.
    residual = int(a)*int(b)-int(d)**2
    require(residual >= 0, 'negative residual energy')
    out = dict(n=n, active=row['active'], aligned=d/a if a else None,
               norm_ratio=(b/a)**.5 if a else None,
               direction=d/(a*b)**.5 if a*b else None,
               off_reference_rms=(residual/(3*n*a))**.5 if n and a else None,
               retreat_fraction=row['retreat']/a if a else None,
               excess_fraction=row['excess']/a if a else None)
    for field in ('level','contrast','chroma','offaxis','span'):
        if field in row:
            out[field+'_delta'] = (row[field]-row['v3_'+field])/n if n else None
    for field in ('contrast_gain','contrast_drop','chroma_gain','chroma_drop','aligned_delta'):
        if field in row:
            out[field] = row[field]/n if n else None
    for key in ('under_half','erased','opposite','novel','extra_clip','new_black','lifted_black',
                'new_reverse','new_extremum','new_flip'):
        if key in row:
            out[key] = row[key]
    return out


def merge(frames):
    sums = collect([f['totals'] for f in frames])
    return dict(sums=sums, zones={key:summary(r) for key,r in sums.items()})


def measure(x, ref, y):
    all_rows = []
    scores = {}
    for i,name in enumerate(NAMES):
        frames = []
        for t in TIMES:
            row = totals(x[i,t],ref[i,t],y[i,t])
            frames.append(dict(scene=name,t=t,totals=row))
        scores[name] = dict(**merge(frames), frames=frames)
        all_rows.extend(frames)
    return dict(scenes=scores, all=merge(all_rows))


def identity(lab, model, power, group, method, recs, host):
    require(len(recs)==2, 'two runs required')
    series.align(*recs)
    driver = read(E/'wave40b.json')['driver_sha256']
    pair = (g.EXTRA[method]['bindings'] if method in g.EXTRA else
            dict(zip(g.build.PAIR,g.build.PAIRS[method][1:],strict=True)))
    name, weight = g.build.MODEL[model]
    expected = dict(model=model,method=method,strength=float(power),scene=group,frames=30,driver=driver,
                    files={'trained':host['host']['trained'],name:weight,**pair},env=g.w.MODEL_ENV)
    paths = []
    for record,trial in zip(recs,series.trials(group),strict=True):
        prefix = '' if power=='3' else 'p'+power+'-'
        folder = lab/'large'/('wave-'+driver[:16])/(prefix+model+'-'+method+'-'+trial)
        require(folder.is_dir() and not folder.is_symlink() and
                read(folder/'record.json') == record and read(folder/'launch.json') == expected and
                all(record[k] == v for k,v in expected.items()), 'record or launch')
        log = folder/'run.log'
        require(sha(log)==record['log_sha256'],'log')
        width,height,rows = g.validate_log(log.read_text(),int((folder/'status').read_text()),
                                            model,group,30,power)
        path = folder/'colour.rgba'
        require([width,height] == record['size'] == [640,384] and rows == record['measurements'] and
                sha(path) == record['rgba_sha256'] and
                g.check_pixels(path,width,height,rows) == record['frame_sha256'], 'capture')
        paths.append(path)
    require(not paths[0].samefile(paths[1]) and filecmp.cmp(*paths,shallow=False), 'repeat')
    return paths


def evidence(model,power,group,method,filename=None):
    require(power in g.POWERS and group in sc.scenes.SETS and model in g.MODELS, 'fixed scene')
    methods = series.methods(power,[] if method=='v3' else [method])
    default = '-'.join([model,power,group,*methods])+'.json'
    f = E/'real'/(filename or default)
    require(f.parent == E/'real' and f.name.startswith('-'.join([model,power,group,'v3'])) and
            f.suffix=='.json' and f.is_file() and not f.is_symlink(), 'missing official evidence '+default)
    data = read(f)
    require((data['model'],data['power'],data['group']) == (model,power,group) and
            all(len(data['records'][m]) == 2 for m in methods), 'evidence identity')
    if method != 'v3':
        score = data['score']
        require(score['group']==group and score['frames']==list(TIMES) and
                score['scorer_sha256']==sha(Path(sc.__file__)) and score['manifest_sha256']==sc.PIN and
                score['inputs']==read(sc.MANIFEST)['series'][group], 'missing score or changed source')
        for key in ('v3',method):
            row = score['methods']['V3' if key=='v3' else key]
            require(row['sha256']==data['records'][key][0]['rgba_sha256'] and
                    all([frame['t'] for frame in row['scenes'][n]['frames']]==list(TIMES) for n in NAMES),
                    'score does not cover this capture')
        control = E/'real'/('-'.join([model,power,group,'v3'])+'.json')
        if control.exists():
            require(read(control)['records']['v3']==data['records']['v3'],'separate V3 record changed')
    return f,data,methods


def run(lab,model,power,group,method,filename=None):
    # No candidate raw files are read before both matching official records exist.
    f,data,methods = evidence(model,power,group,method,filename)
    pin = sha(f)
    require(sc.TIMES == TIMES and sc.scenes.SHAPE == (3,10,384,640), 'score scope')
    host = read(E/'scene_host41.json')
    item = host['inputs'][group]
    require(sha(lab/'scenehost41'/(group+'.raw')) == data['inputs_sha256'] == item['sha256'] and
            sha(lab/'scenehost41'/'trained') == host['host']['trained'], 'host')
    x, mv, source = sc.inputs(group,lab/'scenes'/'output'/(group+'.npz'))
    require(source == item['source'],'host/scene mismatch')
    del mv
    paths = {m:identity(lab,model,power,group,m,data['records'][m],host) for m in methods}
    a = paths['v3'][0]
    b = paths[method][int(method=='v3')]
    require(not a.samefile(b), 'separate files')
    ref = np.memmap(a,mode='r',dtype='u1',shape=SHAPE+(4,))[...,:3]
    test = np.memmap(b,mode='r',dtype='u1',shape=SHAPE+(4,))[...,:3]
    stats = measure(x,ref,test)
    require(sha(f)==pin and all(sha(path)==record['rgba_sha256'] for m in methods for path,record in
                                zip(paths[m],data['records'][m],strict=True)), 'changed during audit')
    if method=='v3':
        for section in [stats['all'],*stats['scenes'].values()]:
            for row in section['zones'].values():
                require(all(v == 0 or v is None for k,v in row.items() if
                            k not in ('n','active','aligned','norm_ratio','direction')) and
                        all(row[k] is None or abs(row[k]-1)<1.e-12 for k in
                            ('aligned','norm_ratio','direction')), 'nonzero repeated V3')
    src = [Path(__file__),HERE/'test_character.py',Path(sc.__file__),Path(series.__file__),
           Path(g.__file__),E/'scene_host41.json',sc.MANIFEST]
    return dict(model=model,power=power,group=group,method=method,frames=list(TIMES),
                reference='v3',control_replay=(method=='v3'),evidence=f.name,evidence_sha256=pin,
                sources={p.name:sha(p) for p in src},
                captures={m:[rec['rgba_sha256'] for rec in data['records'][m]] for m in methods},
                **stats)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('lab',type=Path)
    cli.add_argument('model',choices=g.MODELS)
    cli.add_argument('power',choices=g.POWERS)
    cli.add_argument('group',choices=sc.scenes.SETS)
    cli.add_argument('method')
    cli.add_argument('--evidence',help='Filename within evidence/real for joint reports')
    group = cli.add_mutually_exclusive_group()
    group.add_argument('--save',action='store_true')
    group.add_argument('--verify',action='store_true')
    args = cli.parse_args()
    report = run(args.lab.resolve(), args.model, args.power, args.group, args.method, args.evidence)
    file = HERE/('-'.join([args.model,args.power,args.group,args.method])+'.json')
    text = json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n'
    if args.save:
        with file.open('x') as out:
            out.write(text)
    if args.verify:
        require(file.read_text()==text,'different replay')
    print(json.dumps(report['all']['zones'],allow_nan=False,indent=2))


if __name__=='__main__':
    main()
