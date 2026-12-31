"""Versioned paired evaluation. Physical T, gameplay and Silver stay separate."""
import json,gzip,subprocess
from pathlib import Path
import numpy as np
import torch
import fast,fit2,spatial,scene2,measure2,phase2,stress2,temporal2,guarded2
ROOT=Path(__file__).resolve().parent
MODELS=ROOT/'models'
EV=ROOT/'evidence'
CONFIG=json.loads((ROOT/'configs/thresholds.json').read_text())

def save(path,d):
    data=(json.dumps(d,indent=None if path.suffix=='.gz' else 2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    if path.suffix=='.gz':data=gzip.compress(data,mtime=0)
    if path.exists() and path.read_bytes()!=data: raise FileExistsError(path)
    path.write_bytes(data)
def load(path):
    b=path.read_bytes()
    return json.loads(gzip.decompress(b) if path.suffix=='.gz' else b)
def classic(x):
    p=np.pad(x,((0,0),(1,1),(1,1),(0,0)),'edge')
    high=x-.25*(p[:,2:,1:-1]+p[:,:-2,1:-1]+p[:,1:-1,2:]+p[:,1:-1,:-2])
    return np.clip(x*1.06+.1*high,0,1)
def inference(m):
    return lambda x:spatial.predict(m,x)
def methods(main='s32'):
    color=np.array(load(MODELS/'color.json')['coef'])
    net=spatial.decode((MODELS/(main+'.g2')).read_bytes())
    torch.manual_seed(391)
    paths={'raw':lambda x:x,'bypass':lambda x:x.copy(),'classic':classic,'random':inference(spatial.Net(net.w)),
         'A1':phase2.a1,'color':lambda x:(x@color[:3]+color[3]).clip(0,1).astype('f')}
    for k in ['refit','local','center','pixel','refit-aligned']:
        m=fit2.make(k.split('-')[0])
        m.load_state_dict({n:torch.tensor(v) for n,v in fit2.npz(MODELS/(k+'.npz')).items()})
        paths[k]=inference(m)
    for k in ['s8','s16','s32']:
        paths[k]=inference(spatial.decode((MODELS/(k+'.g2')).read_bytes()))
    paths["F"]=inference(fast.decode((MODELS/"fast.g2").read_bytes()))
    return paths

def series(path,funcs,main,gate):
    d=fit2.npz(path)
    x,x0=d['x'],d['x0']
    rows={}
    for k,fn in funcs.items():
        y,y0=fn(x),fn(x0)
        rows[k]=measure2.score(d,y,y0)
        if k==main and gate:
            for mode,guide in [('simple','true'),('geometry','true'),('learned','true'),('learned','none'),('learned','estimate'),('learned','reset')]:
                def apply(suffix,pred):
                    inputs={name:d[name+suffix] for name in ('x','mv','depth')}
                    inputs['cut']=d['cut']
                    return temporal2.run(inputs,lambda _:pred,mode,gate,guide)
                value=measure2.score(d,apply('',y),apply('0',y0))
                rows['T-'+mode+'-'+guide]=value
    return rows
def metrics(rows):
    result={}
    for method in next(iter(rows.values())):
        by_scene={name:r[method] for name,r in rows.items()}
        total={}
        for k in next(iter(by_scene.values())):
            if k.endswith(('_coverage','_n')):continue
            pairs=[(name,v[k]) for name,v in by_scene.items() if v[k] is not None]
            total[k]=float(np.mean([v for name,v in pairs])) if pairs else None
        total['worst']=max((s for s in by_scene if by_scene[s]['mae'] is not None),key=lambda s:by_scene[s]['mae'],default=None)
        result[method]=total
    return result
def interval(delta,names):
    seed,count,level=CONFIG['bootstrap']
    rng=np.random.default_rng(seed)
    groups={}
    for n,v in zip(names,delta):groups.setdefault(n.rsplit('-',1)[0],[]).append(v)
    values=np.array([np.mean(x) for x in groups.values()])
    vals=rng.choice(values,(count,len(values))).mean(1)
    return [float(v) for v in np.quantile(vals,[(1-level)/2,(1+level)/2])]
def compare(rows,main,repeat_floor):
    report={}
    for other in next(iter(rows.values())):
        if other==main:continue
        row={}
        for metric in ['mae','texture','gradient','luma','chroma','shadow','flicker','dark_flicker','surface_jump23',
                       'ghost1','reverse1','ghost2','reverse2','ghost3_6','reverse3_6','ghost7p','reverse7p',
                       'background1','background2','background3_6','background7p','clip','extra_clip_x','hud_mae','hud_auto_mae',
                       'hud_masked_mae','hud_ring_mae','hud_false_positive','black','static_mae','moving_mae',
                       'slow_mae','fast_mae','new_mae','dark_mae','contrast_mae']+[
                           f'mat{i}_{k}' for k in ['mae','texture','flicker','chroma','gradient'] for i in range(1,7)]:
            support=metric[:-4] if metric.endswith('_mae') and not metric.startswith('hud') else metric
            if metric=='hud_ring_mae':support='hud_ring'
            if support.startswith('mat') and not support.endswith('flicker'):support=support[:4]
            pairs={s:r[other][metric]-r[main][metric] for s,r in rows.items()
                if all(r[q][metric] is not None and r[q].get(support+'_n',0)>=CONFIG['mask_min']*(3 if metric in ('clip','extra_clip_x') else 1) for q in (other,main))}
            if not pairs:
                row[metric]=dict(n=0,families=0,ci=None,sufficient=False,improved=False,no_regression=False);continue
            ci=interval(list(pairs.values()),list(pairs))
            valid=len(set(k.rsplit('-',1)[0] for k in pairs))>=CONFIG['scene_min']
            row[metric]=dict(n=len(pairs),families=len(set(k.rsplit('-',1)[0] for k in pairs)),ci=ci,deltas=pairs,worst=min(pairs,key=pairs.get),sufficient=valid,
                improved=valid and ci[0]>max(repeat_floor,CONFIG['quality']['min_benefit']),
                no_regression=valid and min(min(pairs.values()),ci[0])>=-CONFIG['quality']['max_regression'])
        report[other]=row
    return report
def evaluate(root,split,out,main='s32',gate=None):
    paths=scene2.verify(split,root/split)
    methods_to_test=methods(main)
    rows={}
    for p in paths:
        rows[p.stem]=series(p,methods_to_test,main,gate)
        print(split,p.stem,round(rows[p.stem][main]['mae'],6),flush=True)
    out.mkdir(exist_ok=True,parents=True)
    summary=metrics(rows)
    save(out/'rows.json.gz',rows)
    save(out/'summary.json.gz',summary)
    repeat=max(a['repeat_max'] for a in load(root/split/'manifest.json')['scenes'])
    save(out/'paired.json.gz',compare(rows,main,repeat))
    save(out/'manifest.json',load(root/split/'manifest.json'))
    return summary
def diagnostics(out):
    res={}
    for k,fn in methods().items():
        res[k]=dict(shift=phase2.sweep(fn),patch=measure2.patch_score(lambda d:fn(d['x'])),events=stress2.sweep(fn))
        print(k,res[k]['shift']['phase_max'],res[k]['shift']['bright_peak'],flush=True)
    save(out/'spatial.json.gz',res)
def train_temporal(root,out,main):
    paths=scene2.verify('train',root/'train')
    dev=scene2.verify('dev',root/'dev')
    fn=methods(main)[main]
    gate=temporal2.fit(paths,fn)
    gate['parent']=scene2.sha(MODELS/(main+'.g2'))
    save(out/'gate.json',gate)
    save(out/'guide.json.gz',temporal2.stress(dev,fn,gate))
    save(out/'guard-dev.json',guarded2.compare(dev,fn,gate))
    return gate
def heldout(root,out):
    lock=load(EV/'exam-lock.json')
    if not lock.get('files') or any(k not in lock['files'] for k in
        ('configs/thresholds.json','evaluate2.py','measure2.py','models/gate.json','scene2.py','models/s32.g2','evidence/training.json')):
        raise ValueError('incomplete lock')
    if load(MODELS/'gate.json')['parent']!=scene2.sha(MODELS/(lock['selected']+'.g2')):
        raise ValueError('gate mismatch')
    for k,v in lock['files'].items():
        if scene2.sha(ROOT/k)!=v:raise ValueError('lock mismatch '+k)
    if ((ROOT.parents[2]/'.git').exists() and subprocess.check_output(
        ['git','show','HEAD:./evidence/exam-lock.json'],cwd=ROOT)!=(EV/'exam-lock.json').read_bytes()):
        raise ValueError('missing commit')
    scene2.generate('exam',root/'exam')
    return evaluate(root,'exam',out,lock['selected'],load(MODELS/'gate.json'))
