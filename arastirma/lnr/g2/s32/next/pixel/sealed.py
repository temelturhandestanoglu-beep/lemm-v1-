"""Separated, one-shot family tests. The caller must supply a sealed raw evaluator."""
import json,hashlib,os
from pathlib import Path
import numpy as np
from integrity import must,sha
GOOD,BAD,UNK,NONE='GEÇTİ','KALDI','BELİRSİZ','ÖLÇÜLMEDİ'
DOMAINS=('physical','geometry','game','silver')
SIGNALS=('fp32','srgb8')
BIND=('weights','model_format','shader','precision','runtime','configuration','generator','measurement','source','exclusions')
def combine(values):
    values=list(values)
    must(all(v in (GOOD,BAD,UNK,NONE) for v in values),'unknown status')
    if BAD in values:return BAD
    if UNK in values:return UNK
    if NONE in values or not values:return NONE
    return GOOD
def digest(item):
    return hashlib.sha256(json.dumps(item,sort_keys=True,allow_nan=False,separators=(',',':')).encode()).hexdigest()

def freeze(kind,binding,families,exclude,groups):
    must(kind in DOMAINS and set(binding)==set(BIND) and all(binding.values()),'pins')
    must(binding['exclusions']==digest(sorted(exclude)),'exclusions')
    names=[v['family'] for v in families]
    must(names and len(names)==len(set(names)) and not set(names)&set(exclude),'families')
    for f in families:must(set(f)=={'family','geometry','material','route','input','target','lamp'} and all(f.values()),'recipe')
    for k in ('geometry','input','target'):
        must(len({f[k] for f in families})==len(names),'repeat '+k)
    must(len(groups)==len(set(groups)) and groups,'groups')
    return dict(kind=kind,binding=binding,families=families,groups=groups,exclude=sorted(exclude),
                signals=list(SIGNALS),seed=2027,draws=4000,min_pixels=64,min_families=8)

def consume(root,doc,expected,eligible,measure):
    must(eligible is True,'open veto')
    must(digest(doc)==expected,'seal')
    new=freeze(doc['kind'],doc['binding'],doc['families'],doc['exclude'],doc['groups'])
    must(doc==new,'protocol')
    # Consume before the first target read. Crash and invalid evidence also spend it.
    root=Path(root)
    root.mkdir(exist_ok=True,parents=True)
    with (root/(doc['kind']+'-'+expected+'.spent')).open('x') as f:
        f.write(expected);f.flush();os.fsync(f.fileno())
    result=measure(doc)
    must(digest(doc)==expected and result['seal']==expected,'changed during read')
    must(set(result['panels'])==set(SIGNALS),'transfers')
    return {s:paired(result['panels'][s],doc) for s in SIGNALS}

def paired(rows,doc):
    families=doc['families']
    groups=doc['groups']
    must(len(rows)==len(families),'incomplete')
    n=len(families)
    cols=['ref','y','noise']
    draw=np.random.default_rng(2027).integers(0,n,(4000,n))
    for row,src in zip(rows,families):
        must(row['recipe']==src and set(row['groups'])==set(groups),'family or groups')
    items={}
    for key in groups:
        masks=[row['groups'][key] for row in rows]
        must(all(type(r['n'])==int and r['n']>=0 for r in masks),'mask')
        a=np.array([[r[k] for k in cols] for r in masks],dtype='d')
        must(np.isfinite(a).all() and a.min()>=0,'range')
        x,y,noise=a.T
        b=x-y
        ci=np.quantile(b[draw].mean(1),[.025,.975])
        net=np.quantile((b-noise)[draw].mean(1),[.025,.975])
        worst=float((b-noise).min())
        valid=(np.array([v['n'] for v in masks])>=64)
        status=UNK
        if ((b+noise<-.001)&valid).any():status=BAD
        elif n>=8 and valid.all():
            if ci[1]<-float(noise.mean()):status=BAD
            elif ci[0]>max(.0001,noise.mean()) and net[0]>0 and worst>=-.001:status=GOOD
        items[key]=dict(status=status,ci=ci.tolist(),net=net.tolist(),worst=worst,
                        families=int(valid.sum()),mean=float(b.mean()),noise=float(noise.mean()))
    return items
