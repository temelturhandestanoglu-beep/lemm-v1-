"""Full time lines first, independent t-1 samples second. No hidden split access."""
from pathlib import Path
import hashlib, json, os, sys
import torch
import numpy as np
import train, pbank, fit2, scene2, learn32, measure2, spatial, pnet
from field import stage,probe
from game.proof import codes,floats
from measure.inputs import geometry
import gmnet as g

def field_geometry(d,split,index,twin=False,camera=False):
    spec=probe.recipe(split,index)
    dep=d['depth'].copy()
    mv=d['mv'].copy()
    for k in range(len(dep)):
        x,y=d['world'][k].transpose(2,0,1).astype('d')
        if twin:
            # Reconstruct the exact double-precision primary ray. The exported
            # float world position can cross procedural material boundaries.
            rx,ry=stage._view(spec,k,stage.W,stage.H,0,stage.H,1.)
            dep[k]=90-stage._surface(spec,rx,ry)[1]
            visible=~d['obj'][k]
            if not np.array_equal(dep[k][visible],d['depth'][k][visible]):
                raise ValueError('field ray mismatch')
        if twin or camera:
            c,s,tx,ty=stage.pose(spec,max(0,k-1))
            b,a=np.indices(x.shape)
            mv[k]=np.stack([c*(x-tx)+s*(y-ty)+(x.shape[1]-1)/2-a,
                            c*(y-ty)-s*(x-tx)+(x.shape[0]-1)/2-b],-1)
    prev=np.concatenate([dep[:1],dep[:-1]])
    mv[d['cut']]=np.nan
    prev[d['cut']]=np.nan
    return dep,mv,prev,dep.copy()

def timeline(split):
    if split not in ('train','dev'):raise ValueError('restricted split')
    for kind,paths in [('ray',scene2.verify(split,train.RAY/split)),('light',learn32.paths(train.LIGHT,split))]:
        for p in paths:
            d=fit2.npz(p)
            yield kind,p.stem,d,lambda twin=False,camera=False:geometry(d,twin,camera)
    for i in range(8):
        d=stage.sequence(split,i)
        yield 'field',probe.FAMILIES[split][i],d,lambda twin=False,camera=False:field_geometry(d,split,i,twin,camera)

def digest(x):return hashlib.sha256(x).hexdigest()
def sources(split):
    root=pnet.ROOT
    paths=[Path(__file__),g.HERE/'gmnet.py',g.HERE/'measure/inputs.py',g.PARENT,
           Path(stage.__file__),Path(probe.__file__),Path(measure2.__file__),Path(pnet.__file__),
           Path(pbank.__file__),Path(scene2.__file__),root/'s32/light32.py',
           root/'s32/next/projection.py',root/'s32/next/contextnet.py',root/'models/s32.g2',
           *(g.HERE.parent.parent/'models'/f'r{i}.lnr' for i in (42,50,52)),
           train.RAY/split/'manifest.json',train.LIGHT/split/'manifest.json']
    return dict(files={str(p.relative_to(root)):g.sha(p) for p in paths},numpy=np.__version__,torch=str(torch.__version__))

def far_planes(x,depth):
    d=np.where(np.isfinite(depth)&(depth>0),depth,0).astype('f')
    lum=x@np.array([.2126,.7152,.0722],'f')
    planes=[]
    def take(a,i,j):
        return np.take(a,np.arange(a.shape[axis])+i+j,axis=axis,mode='clip')
    for r in (30,60,90,max(1,int(x.shape[1]/12+.5))):
        far=np.zeros_like(d)
        for i,j in g.NEAR:
            axis=1 if j else 2
            close=d>0
            for k in (max(1,r//3),max(1,2*r//3),r):
                sampled=take(d,i*k,j*k)
                close=close&(sampled>0)&(abs(sampled-d)<.04*d)
            far+=np.where(close,1.,.125)*(take(lum,i*r,j*r)-lum)/4
        planes.append(torch.from_numpy(far[...,None]))
    return planes

@torch.no_grad()
def build(split):
    rng=np.random.default_rng(391)
    models=[pnet.r.load(g.HERE.parent.parent/'models'/f'r{i}.lnr') for i in (42,50,52)]
    s=spatial.decode((pnet.ROOT/'models/s32.g2').read_bytes())
    rows,meta=[],[]
    for j,(kind,name,d,read) in enumerate(timeline(split)):
        if j%4==0:print(j,kind,name,flush=True)
        x,x0,t,t0=[d[k].astype('f') for k in ('x','x0','t','t0')]
        if j%2 and split=='train':x,x0=floats(codes(x)),floats(codes(x0))
        n,h,w,_=x.shape
        z=d['material']
        valid=~d['hud']
        age=measure2.ages(d)
        _,old=measure2._carry(d,measure2._timeline(d),True)
        norm=np.linalg.norm(old-t0,axis=-1,keepdims=True)
        u=(old-t0)/np.maximum(norm,.02)
        stable=valid&~d['changed']&(np.max(abs(x-x0),-1)<=1e-6)&(np.max(abs(t-t0),-1)<=1e-6)
        age=np.where(stable&(norm[...,0]>=.02),age,0)
        edge=np.logical_or.reduce([g.shift(d['id'],a,b)!=d['id'] for a,b in g.NEAR])
        args=read()
        other=read(True)
        cam=read(False,True)
        moving=np.linalg.norm(d['mv'],axis=-1)>.05
        independent=np.linalg.norm(args[1]-cam[1],axis=-1)>.1
        pairs=list(g.footprint(args[1],args[2],args[3]))
        # Distinct sample coordinates only. Empty classes are never relabelled.
        choices=[]
        for mask,count in [(age==2,96),(age==1,48),(age>2,64),(edge,72),(independent,48),
                           *((z==i,40) for i in range(1,7)),(valid,180)]:
            take=np.flatnonzero(mask&valid)
            choices.extend(rng.choice(take,min(len(take),count),replace=False))
        idx=np.unique(choices)
        ii,yy,xx=idx//(h*w),idx//w%h,idx%w
        ind=(ii,yy,xx)
        f=g.features(np.concatenate([x,x0]))
        a,b=f.chunk(2)
        def pack(rgb,feats,ar,ca):
            normal=g.geo(rgb,*ar)
            camera=normal if ca is ar else g.geo(rgb,*ca,flags=3)
            wide=far_planes(rgb,ar[0])
            return torch.cat([feats,normal,camera,*wide],-1)
        q=pack(x,a,args,cam)
        q0=pack(x0,b,other,read(True,True))
        row={'f':q[ind],'twin':q0[ind],'t':t[ind],'t0':t0[ind],'u':u[ind]}
        keys,weights=[],[]
        for py,px,match,_,_ in pairs:
            prev=(np.maximum(ii-1,0),py[ind],px[ind])
            good=(d['id'][prev]==d['id'][ind])&~d['hud'][prev]&~d['mixed'][ind]&~d['cut'][ii]
            keys.append(torch.cat([q[prev],torch.from_numpy(t[prev])],-1))
            weights.append(match[ind]*good)
        row.update(hist=torch.stack(keys,1),wt=np.stack(weights,-1),age=age[ind],edge=edge[ind],
                   moving=moving[ind],independent=independent[ind],stable=stable[ind],mat=z[ind],family=ii*0+j)
        if split=='train':
            images=pnet.r.tensor(np.concatenate([x,x0]))
            pred=[pbank.expert(m,images,f) for m in models]+[s(images).permute(0,2,3,1)]
            limits=[]
            for y in pred:
                r=y[:n][ind].numpy()
                gap=t[ind]-x[ind]
                error=r-x[ind]
                yes=((error*gap).sum(-1)>0)&((error**2).sum(-1)<=(gap**2).sum(-1))&~edge[ind]
                e=abs(r-t[ind]).mean(-1)
                yes&=(r.min(-1)>=0)&(r.max(-1)<=1)&(e<abs(gap).mean(-1))
                limits.append(np.where(yes,e,1.))
            for k in (1,2):
                y,y0=pred[k].clip(0,1).chunk(2)
                dot=(((y[ind]-y0[ind]).numpy()-(t[ind]-t0[ind]))*u[ind]).sum(-1)
                limits.append(np.maximum(0,dot*(1 if k==1 else -1)))
            row['limits']=np.stack(limits,-1)
        rows.append({k:torch.as_tensor(v,dtype=torch.float32) for k,v in row.items()})
        meta.append(dict(domain=kind,family=name,n=len(idx),frames=len(np.unique(ii)),pixels=int(valid.sum()),
                         classes=[int((z[ind]==k).sum()) for k in range(1,7)],
                         size=[n,h,w],identity=digest(b''.join(r.tobytes() for r in (x,t,*args,*other)))))
    return {k:torch.cat([r[k] for r in rows]) for k in rows[0]},meta

def bank(split):
    source=sources(split)
    key=digest(json.dumps(source,sort_keys=True).encode())
    loc=g.WORK/(split+'-'+key[:12])
    loc.mkdir(parents=True,exist_ok=True)
    path=loc/'rows.npz'
    spec=loc/'identity.json'
    if not spec.exists():
        rows,meta=build(split)
        with (loc/'new').open('wb') as f:np.savez_compressed(f,**{k:a.numpy() for k,a in rows.items()})
        os.replace(loc/'new',path)
        train.record(spec,dict(source=source,sha=g.sha(path),families=meta))
    cfg=json.loads(spec.read_bytes())
    if cfg['source']!=source or g.sha(path)!=cfg['sha']:raise ValueError('data identity')
    data={k:torch.from_numpy(v) for k,v in fit2.npz(path).items()}
    if not all(torch.isfinite(x).all() for x in data.values()):raise ValueError('nonfinite cache')
    return data,cfg

if __name__=='__main__':print(bank(sys.argv[1])[0]['f'].shape)
