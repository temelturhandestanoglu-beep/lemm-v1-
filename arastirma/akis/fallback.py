"""Offline replay of the GPU decision plus an independent current-pair camera fit on weak frames."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import score
import n3_scale as scale
from score import b, n, s

METHODS=('raw','edge','fallback','inside','guarded')
ENGINES=('f5','ffx64')


def request(cut,support):
    return not cut and support<.55


def fit(prev,cur,seed):
    """One shift-seeded multiscale block search. No prior frame model or saved random state."""
    h,w=cur.shape
    factor=2 if w>1280 else 1
    if w%(factor*8) or h%(factor*8):
        raise ValueError('Unsupported block alignment')
    old=n.H,n.W,n.DERINLIKSIZ,n.LIM
    try:
        n.H,n.W,n.DERINLIKSIZ,n.LIM=h//factor,w//factor,True,160
        def scaled(im):
            im=im.astype('f')/255
            return n.kucult(im) if factor==2 else im
        a,z=scaled(cur),scaled(prev)
        shift=scale.global_seed(a,z,12,12)
        init=np.broadcast_to(np.asarray(shift,float),a.shape+(2,))
        blocks,texture,_=n.blok_akis_ince(a,z,init)
        centres=np.full(texture.shape,.5)
        model,support=n.kamera_kestir(blocks,texture,centres,np.random.default_rng(seed),
                                      n.odak_piksel(n.W,70)*1.15)
        return dict(shift=[v*factor for v in shift],scale=factor,support=float(support),
                    model=None if model is None else scale.model_at_scale(model,factor).tolist())
    finally:
        n.H,n.W,n.DERINLIKSIZ,n.LIM=old


def prepare(name,images,folder,seed):
    checksum=hashlib.sha256(images.tobytes()).hexdigest()
    needed=set()
    for mode in ENGINES:
        with np.load(folder/(mode+'-'+name+'.npz')) as d:
            assert d['sha256'].item()==checksum
            models,cuts=d['models'],d['cuts']
            needed.update(t for t in range(1,len(images)) if request(cuts[t],models[t,10]))
    return {t:fit(images[t-1],images[t],seed) for t in sorted(needed)}


def moves_one_cell(raw):
    """An exploratory cost gate using the same 32 by 18 sample lattice as the GPU fit."""
    h,w=raw.shape[:2]
    shifts=b.CameraFit.sample(raw)[:,2:]
    spans=np.maximum(np.abs(shifts[:,0])/(w/32),np.abs(shifts[:,1])/(h/18))
    return np.count_nonzero(spans>=1)>len(spans)//2


def guarded(raw,proposal,eligible):
    """Require agreement across a complete 5 by 5 patch. Only a post-hoc control."""
    if not eligible or proposal is raw:
        return raw
    changed=np.any(proposal!=raw,axis=-1)
    if not changed.any():
        return raw
    interior=b.box(changed.astype('f'))==1.
    return np.where(interior[...,None],proposal,raw)


def choose(older,current,xy,flow,edge,cut,support,extra):
    candidate=edge
    wide=edge
    if request(cut,support):
        assert extra is not None and np.array_equal(edge,flow)
        if extra['model'] is not None and extra['support']>=.55:
            model=np.asarray(extra['model'])
            cam=b.project_n3(model,xy).astype('<f2').astype('f')
            if np.isfinite(cam).all():
                _,enter,_,rescue=b.decide(older.astype('f'),current.astype('f'),xy,flow,cam,
                                           extra['support'],np.zeros(current.shape,bool))
                candidate=np.where(rescue[...,None],cam,flow)
                wide=np.where((rescue|enter)[...,None],cam,flow)
    # Simulate pre-screening separately. The other controls still need every weak-frame fit.
    eligible=not cut and (support>=.55 or moves_one_cell(flow))
    return dict(raw=flow,edge=edge,fallback=candidate,inside=wide,guarded=guarded(flow,wide,eligible))


def replay(name,mode,folder,images,truth,options):
    h,w=images.shape[1:]
    xy=b.grid(h,w)
    x,y=xy
    with np.load(folder/(mode+'-'+name+'.npz')) as d:
        engine,models,cuts,idx,repl=[d[k] for k in ('flow','models','cuts','index','replacement')]
    results=[]
    last={}
    for t in range(1,len(images)):
        raw=engine[t].astype('f')
        edge=raw.copy()
        mask=(idx//(w*h)==t)
        edge.reshape(-1,2)[idx[mask]%(w*h)]=repl[mask]
        weak=bool(request(cuts[t],models[t,10]))
        extra=options[t] if weak else None
        outputs=choose(images[t-1],images[t],xy,raw,edge,cuts[t],models[t,10],extra)
        # Only now use the known geometry for scoring.
        outside=(x+raw[...,0]<0)|(x+raw[...,0]>w-1)|(y+raw[...,1]<0)|(y+raw[...,1]>h-1)
        gt,vis,ids=truth(t)
        masks=score.groups(name,t,vis,ids,x,y,outside)
        if t>1:
            u=np.rint(np.nan_to_num(x+gt[...,0].astype(float))).clip(0,w-1).astype('i')
            v=np.rint(np.nan_to_num(y+gt[...,1].astype(float))).clip(0,h-1).astype('i')
            common=vis&previous[v,u]
        else:
            common=np.zeros_like(vis)
        previous=vis
        row=dict(t=t,weak=weak,screened=bool(weak and moves_one_cell(raw)),support=float(models[t,10]),cut=int(cuts[t]),fit=extra,fields={})
        for key,field in outputs.items():
            chosen=np.any(field!=raw,axis=2)
            if key not in ('inside','guarded'): assert not np.any(chosen&~outside)
            if not weak and key in ('fallback','inside'): assert np.array_equal(field,edge)
            delta=field-gt
            jump=np.linalg.norm(delta-last[key][v,u],axis=-1)>1 if t>1 else common
            last[key]=delta
            err=np.linalg.norm(delta,axis=-1)
            bad=err>4
            if key=='raw':
                first,initial=bad,jump
            values=dict(changed=int(chosen.sum()),unscored=int((chosen&~vis).sum()),groups={})
            flags=(bad,bad&~first,first&~bad,common,jump&common,jump&common&~initial,initial&common&~jump)
            for area,valid in masks.items():
                if area not in ('all','background','object','hud','thin','near','far'): continue
                values['groups'][area]=[int(valid.sum()),float(err[valid].sum(dtype=float)),
                                         *[int((valid&test).sum()) for test in flags]]
            row['fields'][key]=values
        results.append(row)
    return results


def run(name,folder,out,cache=None,seed=1):
    images,truth,_=score.source(name,cache)
    options=prepare(name,images,folder,seed)
    print('Fits',name,[(t,c['shift'],round(c['support'],3)) for t,c in options.items()],flush=True)
    data=dict(name=name,seed=seed,keys=score.KEYS,checksum=hashlib.sha256(images.tobytes()).hexdigest())
    for m in ENGINES:
        data[m]=replay(name,m,folder,images,truth,options)
        vals={k:np.sum([r['fields'][k]['groups']['all'] for r in data[m]],axis=0) for k in METHODS}
        print(name,m,*(round(a[1]/a[0],5) for a in vals.values()),flush=True)
    out.mkdir(exist_ok=True,parents=True)
    (out/(name+'.json')).write_text(json.dumps(data,allow_nan=False)+'\n',encoding='utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--scenes',nargs='+',choices=s.NEW+s.SMALL,default=s.NEW+s.SMALL)
    parser.add_argument('--seed',type=int,default=1)
    args=parser.parse_args()
    for scene in args.scenes:
        run(scene,args.data,args.out,seed=args.seed)
