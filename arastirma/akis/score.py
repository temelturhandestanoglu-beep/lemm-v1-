"""Compare matched engines, the frozen CPU rule and the current-frame shader output."""
from pathlib import Path
import hashlib
import sys
import json
import argparse
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenes as s
import bolgesel as b
import n3_prototip as n
import bolgesel_olcum as old

KEYS = ['n','error','over4','new4','removed4','tracked','jumps','new','removed']
MODES = ['raw','camera','rescue','border','gpu','n3']


def source(name, cache=None):
    if name in s.NEW:
        if cache:
            ims = np.load(cache/(name+'.npy'))
            def truth(t):
                with np.load(cache/f'{name}-{t}.npz') as a:
                    return a['gt'],a['vis'],a['ids']
            def reference():
                for t in range(1,len(ims)):
                    yield np.load(cache/f'{name}-N3-{t}.npy')
        else:
            ims = np.array(list(s.render(name)))
            def truth(t):
                return s.reference(name,t)
            def reference():
                for field,_,_ in b.n3_images(ims,1):
                    yield field
    else:
        n.W,n.H=480,272
        if cache:
            with np.load(cache/'scenes'/f'{name}.npz') as src:
                ims=src['frames']
                seq=list(zip(src['gt'],src['vis'],src['obj']))
            def reference():
                with np.load(cache/'flow'/f'{name}.npz') as a:
                    yield from a['vec']
        else:
            if name in s.parallax.SCENES:
                im,seq,_=s.parallax.sequence(n,name)
            elif name=='720p':
                im,seq=s.old.wide.plane(1280,720,s.old.ANGLES,1280)
            elif name=='layers':
                im,seq=s.old.transitions.test.layers()
            else:
                angles={'fast':[-20+4*i for i in range(12)],'slow':[-5+1.15*i for i in range(12)],
                        'reversal':[0,2,4,8,14,16,12,6,0,-6,-8,-8,-5,-2]}
                im,seq=s.old.transitions.room(angles[name])
            ims=np.asarray(im)
            def reference():
                for field,_,_ in b.n3_images(ims,1):
                    yield field
        def truth(t):
            return seq[t-1]
    return ims,truth,reference()


def groups(name,t,vis,ids,x,y,outside):
    h,w=vis.shape
    if name in s.NEW:
        maps=dict(all=vis,object=vis&(ids>=2),thin=vis&(ids==3),hud=vis&(ids==-2),
                  background=vis&((ids==0)|(ids==1)),near=vis&(ids==1),far=vis&(ids==0))
    else:
        maps=old.masks(name,t,vis,ids,None,x)
    edge=(x<.1*w)|(x>=.9*w)|(y<.1*h)|(y>=.9*h)
    maps.update(outside=vis&outside,outer=vis&outside&edge,interior=vis&outside&~edge)
    return maps


def evaluate(name,mode,data,lib,cache=None):
    im,truth,n3=source(name,cache)
    h,w=im.shape[1:]
    path=data/(mode+'-'+name+'.npz')
    with np.load(path,allow_pickle=False) as a:
        assert hashlib.sha256(im.tobytes()).hexdigest()==a['sha256'].item(),name
        raw,cuts,models,idx,repl=[a[k] for k in ['flow','cuts','models','index','replacement']]
    assert raw.shape==(*im.shape,2) and np.isfinite(raw).all() and raw[1:].any()
    assert len(np.unique(idx))==len(idx) and len(repl)==len(idx)
    xy=b.grid(h,w)
    x,y=xy
    seed=n.odak_piksel(w,70)*1.15
    focal=seed
    previous=np.zeros((h,w),bool)
    last,totals,rows={}, {}, []
    for t in range(1,len(im)):
        flow=raw[t].astype('f')
        outside=(x+flow[...,0]<0)|(x+flow[...,0]>w-1)|(y+flow[...,1]<0)|(y+flow[...,1]>h-1)
        # Both estimates are complete before the scoring masks are evaluated.
        model=lib.solve(lib.sample(flow),w,focal) if not cuts[t] else None
        focal=seed if model is None else model[9]
        camera=flow if model is None else b.project(model,xy).astype('<f2').astype('f')
        support=0. if model is None else float(model[10])
        _,_,previous,rescue=b.decide(im[t-1].astype('f'),im[t].astype('f'),xy,flow,camera,support,previous)
        if cuts[t]:
            previous.fill(False)
        gpu=flow.copy()
        mask=(idx//(w*h)==t)
        gpu.reshape(-1,2)[idx[mask]%(w*h)]=repl[mask]
        changed=np.any(gpu!=flow,axis=-1)
        assert not np.any(changed & ~outside)
        assert not np.any(changed) or (models[t,10]>=.55 and not cuts[t])
        answers=dict(raw=flow,camera=camera,rescue=np.where(rescue[...,None],camera,flow),
                     border=np.where((rescue|previous)[...,None],camera,flow),gpu=gpu,
                     n3=next(n3).astype('<f2').astype('f'))
        gt,vis,ids=truth(t)
        labels=groups(name,t,vis,ids,x,y,outside)
        if last:
            u=np.rint(np.nan_to_num(x+gt[...,0].astype(float))).clip(0,w-1).astype('i')
            v=np.rint(np.nan_to_num(y+gt[...,1].astype(float))).clip(0,h-1).astype('i')
            common=vis & previous_vis[v,u]
        else:
            common=np.zeros_like(vis)
        previous_vis=vis
        row=dict(t=t,cut=int(cuts[t]),cpu=support,gpu=float(models[t,10]),changed=int(changed.sum()),
                 unscored=int((changed&~vis).sum()),only_gpu=int((changed&~rescue).sum()),
                 only_cpu=int((rescue&~changed).sum()),fields={})
        for key,out in answers.items():
            assert np.isfinite(out).all()
            delta=out-gt
            err=np.linalg.norm(delta,axis=-1)
            jump=np.linalg.norm(delta-last[key][v,u],axis=-1)>1 if t>1 else common
            last[key]=delta
            bad=err>4
            if key=='raw':
                before,base=bad,jump
            events=(bad,bad&~before,before&~bad,common,jump&common,jump&common&~base,base&common&~jump)
            for area,valid in labels.items():
                result=[int(valid.sum()),float(err[valid].sum(dtype=float))]+[int((valid&test).sum()) for test in events]
                totals.setdefault(key,{}).setdefault(area,np.zeros(len(KEYS)))[:]+=result
                if area=='all':
                    row['fields'][key]=result
        rows.append(row)
    summary={key:{area:{k:float(v) if k=='error' else int(v) for k,v in zip(KEYS,values)}
                  for area,values in by.items()} for key,by in totals.items()}
    assert sum(q['changed'] for q in rows)==len(idx)
    for key,by in summary.items():
        for area,a in by.items():
            ref=summary['raw'][area]
            assert a['over4']==ref['over4']+a['new4']-a['removed4']
            assert a['jumps']==ref['jumps']+a['new']-a['removed']
            assert a['n']==ref['n'] and a['tracked']==ref['tracked']
    return dict(scene=name,engine=mode,keys=KEYS,frames=rows,summary=summary,
                input_sha256=hashlib.sha256(im.tobytes()).hexdigest(),npz_sha256=hashlib.sha256(path.read_bytes()).hexdigest())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data',type=Path)
    parser.add_argument('library',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--scenes',nargs='+',choices=s.NEW+s.SMALL,default=s.NEW+s.SMALL)
    parser.add_argument('--engines',nargs='+',choices=['ffx','ffx64','f5'],default=['ffx','f5'])
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    for name in args.scenes:
        for mode in args.engines:
            result=evaluate(name,mode,args.data,b.CameraFit(args.library))
            (args.output/f'{mode}-{name}.json').write_text(json.dumps(result,allow_nan=False)+'\n',encoding='utf8')
            print(mode,name,flush=True)
