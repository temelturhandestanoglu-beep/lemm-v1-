"""Paired analysis using actual recorded V3 clips. Python 3.11+, NumPy.
Example: python3 analyze.py path/to/extracted-artifact --out results.json
"""
from pathlib import Path
import hashlib
import json
import argparse
import sys
import numpy as np
import alici
import region
import donors
import guard
import select_depth
import last_seen
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import stripe as scoring
import build as stock


def require(cond,msg):
    if not cond:
        raise ValueError(msg)


def sequence(event):
    # Reproduce ONLY training host input planes; labels never enter the methods.
    y,x = np.indices((320,320))
    base = scoring.wall(x,y).astype('u1')
    raw = np.repeat(base[None], 8, axis=0)
    flow = np.zeros((*raw.shape[:3],2), dtype=np.float32)
    depth = np.full(raw.shape[:3],.75,dtype=np.float32)
    for t in range(8):
        if event:
            s = (t,slice(21,300),slice(32+8*t,56+8*t))
            raw[s] = scoring.STRIPE
            depth[s] = .25
            if t:
                flow[s][...,0] = -8
    return (raw,flow,depth)


def check_pair(root,count=14):
    host=json.loads((root/'host.json').read_text())
    require((host.get('challenge')=='cool-2')==(count==6),'unexpected scene')
    if count==6:
        require(hashlib.sha256((HERE/'second.py').read_bytes()).hexdigest()==host['inputs']['ilkiki/second.py'],'wrong scene source')

    def record(i):
        where=root/i
        doc=json.loads((where/'record.json').read_text())
        log=(where/'run.log').read_bytes()
        require(hashlib.sha256(log).hexdigest()==doc['log_sha256'],'unverified log')
        require(log.splitlines()[-1]==f'TRAINED_DEPTH_PASS blocks={count}'.encode(),'missing depth result')
        require(b'measured subgroup=32 subgroups=1 shuffle-mask=ffffffff' in log,'no wave32')
        require(doc['weights']==stock.MODEL[doc['model']][1], 'wrong weight file')
        require(doc['pair']==dict(zip(stock.PAIR,stock.PAIRS['v3'][1:])), 'wrong V3 pair')
        require(len(doc['blocks'])==count and len(doc['jobs'])==count,'job count')
        return doc
    a,b = record('a'),record('b')
    for k in ('jobs','weights','model','driver','binary','build','pair','env'):
        require(a[k]==b[k],'repeat drift: '+k)
    clips={}
    for method,level,scene,guide,policy,k in a['jobs']:
        require(method=='v3' and k not in clips and level in '123','method')
        route='n' if guide=='none' else policy[:1]
        require(k==route+level+scene[:1] and scene in ('stripe','bare'),'label')
        row=a['blocks'][k]
        for name,value in row.items():
            if name!='block_sha256':
                require(value==b['blocks'][k][name], 'repeats differ '+k)
        clip,meta=scoring.read_rgba(root/'a'/(k+'.rgba'))
        require(len(clip)==8 and meta['sha256']==row['rgba_sha256'],'raw output '+k)
        layers=77 if a['model']=='small' else 153
        require([r[:4] for r in row['measurements']]==[[t,1+(t==0),layers*(1+(t==0)),t] for t in range(8)],'network counters')
        clips[k]=clip
    return a,clips


def method(name,planes,base,full):
    raw,flow,z=planes
    if name=='V3':
        return base,np.zeros(z.shape,np.uint8)
    if name in ('guard','guard_flat'):
        return guard.repair(raw,base,flow,z,flat=(name=='guard_flat'))
    if name=='donors':
        return donors.repair(raw,base,flow,z)
    if name in ('region','region_pair'):
        return region.repair(raw,base,flow,z,paired=(name=='region_pair'))
    if name=='same_surface':
        return last_seen.repair(raw,base,flow,z)
    if name=='depth2':
        return select_depth.switch(raw,base,full,flow,z)
    if name in ('local2','local2_noz'):
        return alici.repair(raw,base,flow,None if name.endswith('_noz') else z)
    raise ValueError(name)


def boundaries(pair,control,planes):
    """Cross-age gradients on the visible wall, absent from stripe.detail."""
    z=planes[0][2]
    age=np.zeros_like(z,np.uint8)
    age[1:][z[1:]>z[:-1]]=1
    age[1:][(z[1:]==z[:-1])&(age[:-1]==1)]=2
    rows={}
    for axis in (1,2):
        a,b=(slice(None),)*axis+(slice(None,-1),),(slice(None),)*axis+(slice(1,None),)
        keep=(age[a]!=age[b]) & (z[a]>.5) & (z[b]>.5)
        def g(frame):
            return frame[a][keep].astype('i4')-frame[b][keep]
        v,u,v0,u0=map(g,(*pair,*control))
        for label,f in [('rgb',lambda x:x),('colour',scoring.opponent)]:
            x,y,ref,bare=map(f,(v,u,v0,u0))
            row=rows.setdefault(label,{})
            old=scoring.edges(ref,bare)
            scoring.add(row,n=len(x),mae_sum=scoring.total(abs(x-y)),
                        higher=scoring.total(np.abs(x-y).sum(-1)>np.abs(ref-bare).sum(-1)),
                        lower=scoring.total(np.abs(x-y).sum(-1)<np.abs(ref-bare).sum(-1)))
            for key,found in scoring.edges(x,y).items():
                scoring.add(row,**{key:scoring.total(found),'added_'+key:scoring.total(found&~old[key])})
    return rows



def measure(name,planes,control,full,method_fn=method):
    pairs=[]; audit=[]
    for i,inputs in enumerate(planes):
        base=control[i]
        out,age=method_fn(name,inputs,base,full[i])
        diff=out.astype(np.int16)-base
        hits=np.any(diff,axis=-1)
        z=inputs[2]
        # Oracle used for postcondition checks only. It never controls the correction.
        reveal=np.zeros(z.shape,np.uint8)
        reveal[1:][z[1:]>z[:-1]]=1
        reveal[1:][(z[1:]==z[:-1]) & (reveal[:-1]==1)]=2
        require(not np.any(hits & ((age==0)|(age!=reveal))), 'age violation')
        require(not np.any(hits & (z<.5)), 'moving foreground changed')
        require(not i or not hits.any(), 'bare twin changed')
        if name.startswith('local'):
            require(np.abs(diff).max()<=1 and not np.any(np.diff(diff,axis=-1)),'RGB invariant')
        if name!='depth2':
            require(np.abs(diff).max()<=1,'step limit')
        pairs.append(out)
        audit.append(dict(total=int(hits.sum()),first=int(hits[reveal==1].sum()),second=int(hits[reveal==2].sum()),
                          outside=int(hits[reveal==0].sum()),peak=int(np.max(np.abs(diff))),
                          output=hashlib.sha256(out.tobytes()).hexdigest()))
    data=scoring.analyse(pairs,control)
    key=('n','absolute','trail','reverse','halo','new_halo')
    first={k:sum(r[k] for r in data['ages'][:2]) for k in key}
    for k in ('trail','reverse'):
        first[k]/=first['n']
    first['mae']=first.pop('absolute')/(3*first['n'])
    data.update(changes=audit,first_two=first,boundaries=boundaries(pairs,control,planes))
    return data


def analyse(root,challenge=False):
    import second
    baseline=scoring.wall,scoring.STRIPE
    try:
        if challenge:
            scoring.wall,scoring.STRIPE=second.wall,second.STRIPE
        return score(root,challenge)
    finally:
        scoring.wall,scoring.STRIPE=baseline


def score(root,challenge):
    meta,clips=check_pair(root,6 if challenge else 14)
    model=meta['model']
    result=dict(model=model, pins={k:meta[k] for k in ('weights','driver','binary','pair','build')},
                inputs={k:v['rgba_sha256'] for k,v in meta['blocks'].items()},results={})
    result['scene']='cool-2' if challenge else 'warm-1'
    hashes={} if challenge else json.loads((HERE/'prior.json').read_text())[model]
    result['compared_to_existing']={k:result['inputs'][k]==val for k,val in hashes.items()}
    print('PRIOR',model,result['compared_to_existing'],flush=True)
    planes=[sequence(True),sequence(False)]
    for p in '123':
        def pair(k):
            return [clips[k+p+s] for s in 'sb']
        gain=pair('g')
        full=None if challenge else pair('f')
        no_z=pair('n') if not challenge and p=='3' else gain
        table=result['results'][p]={}
        names=('V3','depth2','local2','same_surface','V3_noz','local2_noz','donors','region','region_pair','guard','guard_flat')
        if challenge:
            names=('V3','guard','guard_flat')
        for name in names:
            base=no_z if name.endswith('_noz') else gain
            data=measure('V3' if name=='V3_noz' else name,planes,base,full if full is not None else [None,None])
            table[name]=data
            print(model,p,name,json.dumps(dict(first=data['first_two'],all=data['summary'],
                  pixels=data['changes'][0]['total'],lost=data['texture']['rgb']['added_lost'],
                  reversed=data['texture']['rgb']['added_reversed']),separators=(',',':')),flush=True)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('artifact',type=Path)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--second',action='store_true')
    args=p.parse_args()
    result=analyse(args.artifact,args.second)
    args.out.write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,allow_nan=False,indent=2)+'\n')

