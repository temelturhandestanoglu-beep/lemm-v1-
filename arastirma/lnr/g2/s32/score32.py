"""Matched scene differences. One experimental unit per independently constructed asset."""
import gzip,json
from pathlib import Path
import numpy as np
import torch
import fit2,spatial,fast,phase2,evaluate2,measure2,light32
from identity import HERE,ROOT,EV,candidate,read,sha,digest,encode,atomic
from game.proof import codes,floats

DOMAINS=('fp32','srgb8')
BASELINES=['raw','identity','classic','random','color','pixel','A1','refit','s32','F','n32']
METRICS=['mae','texture','gradient','chroma','flicker','shadow','black','dark_flicker','extra_clip_x','clip',
         'surface_jump23','static_mae','moving_mae','new_mae','contrast_mae','dark_mae','physical_shadow','contact_mae',
         'static_protect','moving_protect']
METRICS += [f'mat{i}_{k}' for i in range(1,7) for k in ('mae','texture','flicker','chroma','gradient')]
METRICS += [k+i+s for i in ('1','2','3_6','7p') for k in ('ghost','reverse','background')
            for s in (['','_area','_p95'] if k!='background' else [''])]
def functions():
    torch.set_num_threads(1)
    torch.manual_seed(391)
    folder=HERE/'models'
    coef=np.array(read(folder/'color.json')['matrix'])
    z=spatial.Net(32)
    for v in z.parameters():v.detach().zero_()
    torch.manual_seed(391)
    methods=dict(raw=lambda x:x,identity=evaluate2.inference(z),classic=evaluate2.classic,
                 random=evaluate2.inference(spatial.Net(32)),A1=phase2.a1,
                 color=lambda x:(x@coef[:3]+coef[3]).clip(0,1).astype('f'),
                 F=evaluate2.inference(fast.decode((ROOT/'models/fast.g2').read_bytes())))
    for name in ('pixel','refit'):
        net=fit2.make(name)
        net.load_state_dict({k:torch.tensor(v) for k,v in fit2.npz(folder/(name+'.npz')).items()})
        methods[name]=evaluate2.inference(net)
    for name in read(folder/'catalog.json'):
        methods[name]=evaluate2.inference(spatial.decode(candidate(name)[1].read_bytes()))
    return methods

def rgb8(x):
    return floats(codes(x))

def pair(d,fn,domain):
    if domain not in DOMAINS:raise ValueError('precision')
    f=rgb8 if domain=='srgb8' else lambda x:x
    v=dict(d,x=f(d['x']),x0=f(d['x0']))
    y,y0=(f(fn(v[k])) for k in ('x','x0'))
    row=measure2.score(v,y,y0)
    for label,key in [('physical_shadow','shadow'),('contact_mae','contact')]:
        measure2._measure(row,label,abs(y-d['t']),d[key]&~d['hud'])
    # Channel clipping rate uses the channel denominator. Support counts use pixels.
    row['effect']=float(abs(y-v['x'])[~v['hud']].mean())
    row['effect_n']=int((~v['hud']).sum())
    row['p95_rgb']=float(np.percentile(abs(y-d['t']).mean(-1)[~v['hud']],95))
    for k in METRICS:
        if k+'_n' not in row:
            base=k.rsplit('_',1)[0]
            row[k+'_n']=row[base+'_n']
    return row

def nvalid(row,k):
    return row[k+'_n']//(3 if k in ('clip','extra_clip_x') else 1)

def stats(d):
    if not d:return None
    v=np.array(list(d.values()))
    a=np.random.default_rng(2027).choice(v,(4000,len(v))).mean(1)
    return dict(mean=float(v.mean()),p95=float(np.percentile(v,95)),maximum=float(v.max()),minimum=float(v.min()),
                worst=max(d,key=d.get),ci=np.percentile(a,[2.5,97.5]).tolist(),families=len(d))
def compare(rows,name,other,k,noise):
    diffs={}
    for s,r in rows.items():
        a,b=r[name],r[other]
        if min(nvalid(a,k),nvalid(b,k))>=64 and a[k] is not None and b[k] is not None:
            diffs[s]=a[k]-b[k]
    v=stats(diffs)
    result=dict(metric=k,other=other,difference=v,missing=sorted(set(rows)-set(diffs)),gain=False,protection='BELİRSİZ')
    if v is not None:
        if v['maximum']>.001 or v['ci'][1]>.001:result['protection']='KALDI'
        elif len(diffs)>=8:
            result.update(protection='GEÇTİ',gain=-v['ci'][1]>max(.0001,noise))
    return result
def report(obj,name):
    summary={}
    for domain,rows in obj['scores'].items():
        summary[domain]=dict(absolute={k:stats({s:v[name][k] for s,v in rows.items() if v[name][k] is not None
                              and nvalid(v[name],k)>=64}) for k in METRICS+['effect']},
            controls={m:compare(rows,name,m,'mae',obj['repeat']) for m in next(iter(rows.values())) if m!=name},
            regressions={m:[compare(rows,name,m,k,obj['repeat']) for k in METRICS]
                         for m in ['raw','s32','refit','pixel','n32'] if m!=name})
    return summary

def evaluate(split,data,out):
    if split=='exam':
        import gate32
        gate32.check()
    elif split!='dev':raise ValueError('unregistered split')
    paths=light32.verify(split,data)
    manifest=read(data/'manifest.json')
    if split=='dev' and manifest!=read(EV/'dev.json'):raise ValueError('unregistered data')
    if len(set(v['family'] for v in manifest['scenes']))!=8 or len(paths)!=8:raise ValueError('not independent')
    fns=functions()
    ident={k:candidate(k)[0]['sha256'] for k in read(HERE/'models/catalog.json')}
    summary=dict(split=split,models=ident,script=sha(__file__),manifest=sha(data/'manifest.json'),
                 repeat=max(v['repeat_max'] for v in manifest['scenes']))
    out.mkdir(parents=True,exist_ok=True)
    results={}
    for domain in DOMAINS:
        results[domain]={}
        for p in paths:
            path=out/(p.stem+'-'+domain+'.json.gz')
            if not path.exists():
                d=fit2.npz(p)
                light32.registration(d)
                rows={m:pair(d,fn,domain) for m,fn in fns.items()}
                b=gzip.compress(encode(dict(config=summary,scene=sha(p),domain=domain,rows=rows)),mtime=0)
                tmp=path.with_suffix('.part')
                tmp.write_bytes(b)
                tmp.replace(path)
            r=evaluate2.load(path)
            if (r['config']!=summary or r['scene']!=sha(p) or r['domain']!=domain or set(r['rows'])!=set(fns)
                    or r['rows']['identity']!=r['rows']['raw']):raise ValueError('mismatched scores')
            results[domain][p.stem]=r['rows']
            print(domain,p.stem,{m:round(row['mae'],6) for m,row in r['rows'].items()},flush=True)
    obj=dict(summary,scores=results)
    evaluate2.save(out/'all.json.gz',obj)
    return obj
if __name__=='__main__':
    import sys
    evaluate(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]))
