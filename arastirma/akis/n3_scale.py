"""Paired scale experiments against the unchanged N3 prototype. Single-process state is restored."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import scenes
import bolgesel as b
import n3_prototip as n


def global_seed(cur, prev, radius, crop):
    """Use the same support for different radii when crop is fixed."""
    if not 0 < radius <= crop:
        raise ValueError('Search extent exceeds crop')
    for _ in range(3):
        cur,prev=n.kucult(cur),n.kucult(prev)
    h,w=cur.shape
    if 2*crop >= min(h,w):
        raise ValueError('Empty search support')
    c=cur[crop:h-crop,crop:w-crop]
    best=np.inf
    seed=(0,0)
    for dy in range(-radius,radius+1):
        for dx in range(-radius,radius+1):
            cost=np.abs(prev[crop+dy:h-crop+dy,crop+dx:w-crop+dx]-c).mean()
            if cost < best:
                best=cost
                seed=(dx*8,dy*8)
    return seed


def model_at_scale(theta, scale):
    if theta is None:
        return None
    result=theta.copy()
    result[6]+=math.log(scale)
    return result


def estimate(images, radius=12, limit=160, scale=1, crop=None, seed=1):
    """Fit on the actual frames, never on visibility or ground truth."""
    h,w=images.shape[1:]
    if scale not in (1,2) or h%(8*scale) or w%(8*scale):
        raise ValueError('Invalid scale or dimensions')
    old=n.W,n.H,n.DERINLIKSIZ,n.LIM,n.kuresel_kayma
    try:
        n.W,n.H,n.DERINLIKSIZ,n.LIM=w//scale,h//scale,True,limit
        rng=np.random.default_rng(seed)
        chosen=[]
        def search(cur,prev):
            shift=global_seed(cur,prev,radius,radius if crop is None else crop)
            chosen.append(shift)
            return np.broadcast_to(np.asarray(shift,float),cur.shape+(2,)).copy()
        n.kuresel_kayma=search
        blank=np.full((n.H,n.W),.5)
        focal=n.odak_piksel(n.W,70)*1.15
        theta=None
        def prepare(im):
            im=im.astype('f')/255
            return n.kucult(im) if scale==2 else im
        prev=prepare(images[0])
        for im in images[1:]:
            cur=prepare(im)
            _,vec,mask,theta,support=n.kare_akisi(cur,prev,blank,theta,rng,focal)
            prev=cur
            model=model_at_scale(theta,scale)
            if scale!=1:
                # Preserve the local fallback, but project the camera at native pixel centres.
                vec=np.repeat(np.repeat(vec,scale,0),scale,1)*scale
                if model is not None:
                    selected=np.repeat(np.repeat(mask,scale,0),scale,1)
                    vec[selected]=b.project_n3(model,b.grid(h,w))[selected]
            yield vec.astype('<f2'),model,support,chosen[-1]
    finally:
        n.W,n.H,n.DERINLIKSIZ,n.LIM,n.kuresel_kayma=old


def load_images(name, cache=None):
    images=np.load(cache/(name+'.npy')) if cache else np.array(list(scenes.render(name)))
    return images


def reference(name,t,cache=None):
    if cache:
        with np.load(cache/f'{name}-{t}.npz') as a:
            return a['gt'],a['vis'],a['ids']
    return scenes.reference(name,t)


def measure(name,images,cache=None,**params):
    result=[]
    for t,(flow,theta,support,shift) in enumerate(estimate(images,**params),1):
        gt,vis,ids=reference(name,t,cache)
        err=np.linalg.norm(flow.astype('f')-gt,axis=-1)
        assert np.isfinite(err[vis]).all()
        groups={}
        for k,m in [('all',vis),('background',vis&(ids>=0)&(ids<2)),('object',vis&(ids>=2)),
                    ('thin',vis&(ids==3)),('hud',vis&(ids==-2))]:
            groups[k]=[int(m.sum()),float(err[m].sum(dtype=float)),int((err[m]>4).sum())]
        row=dict(t=t,shift=shift,model=None if theta is None else theta.tolist(),support=float(support),
                 groups=groups,flow_sha256=hashlib.sha256(flow.tobytes()).hexdigest())
        result.append(row)
        print(name,params,t,shift,round(support,4),round(groups['all'][1]/groups['all'][0],5),flush=True)
    return dict(scene=name,params=params,sha256=hashlib.sha256(images.tobytes()).hexdigest(),frames=result)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene',choices=scenes.NEW)
    parser.add_argument('output',type=Path)
    parser.add_argument('--cache',type=Path)
    parser.add_argument('--radius',type=int,default=12)
    parser.add_argument('--limit',type=int,default=160)
    parser.add_argument('--scale',type=int,default=1)
    parser.add_argument('--seed',type=int,default=1)
    parser.add_argument('--crop',type=int)
    a=parser.parse_args()
    data=measure(a.scene,load_images(a.scene,a.cache),a.cache,radius=a.radius,limit=a.limit,scale=a.scale,
                 seed=a.seed,crop=a.crop)
    a.output.write_text(json.dumps(data,allow_nan=False)+'\n',encoding='utf8')
