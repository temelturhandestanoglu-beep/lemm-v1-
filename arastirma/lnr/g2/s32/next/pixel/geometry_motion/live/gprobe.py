"""Anonymous paired diagnostics. Raw geometry and images never leave .work."""
from pathlib import Path
import argparse, json, tempfile, gzip, subprocess as sp
from types import SimpleNamespace
import gplay as g
from gplay import WORK,P,N,G,sha,digest,encode,proof,acquire,annotate,np
from game.proof import stats,codes,floats
from screen import paired

def need(x,what):
    if not x:raise ValueError(what)

def read_geo(folder,frame,w=320,h=180):
    def grab(suffix,c):
        return np.fromfile(folder/f'{frame}.{suffix}','<f4').reshape(h,w,c)[::-1].copy()
    a=grab('now',4)
    b=grab('prev',4)
    raw=grab('depth',1)[...,0].astype('d')
    tag=grab('tag',1)[...,0].astype('i')
    poses=np.loadtxt(folder/f'{frame}.pose',ndmin=2)
    need(all(np.isfinite(v).all() for v in (a,b,raw,poses)),'invalid geometry output')
    current=poses[poses[:,0]==0]
    last={(p[2],p[3]):p for p in poses if p[0]==1}
    groups=np.r_[0,current[:,3]][tag]
    d,v,z=a[...,0],a[...,1:3],a[...,3]
    ij=np.indices(d.shape)[::-1].transpose(1,2,0)
    q=ij+v
    valid=(z>0)&(q[...,0]>=0)&(q[...,0]<=w-1)&(q[...,1]>=0)&(q[...,1]<=h-1)
    # Independent route. Invert *default-buffer* nonlinear depth and the current MVP
    # in FP64, instead of using the shader's interpolated eye coordinate.
    world=np.zeros(d.shape+(3,),'d')
    expected=np.full_like(v,np.nan,dtype='d')
    zerr=np.zeros_like(d)
    for p in current:
        m=tag==p[1]
        if not m.any():continue
        clip=np.c_[(ij[m]+.5)*[2/w,-2/h]+[-1,1],raw[m]*2-1,np.ones(m.sum())]
        proj=p[4:20].reshape(4,4).T
        eye=clip@np.linalg.inv(proj).T
        eye/=eye[:,3:4]
        zerr[m]=abs(eye[:,2]+d[m])/d[m]
        local=eye@np.linalg.inv(p[20:].reshape(4,4))
        world[m]=local[:,:3]
        old=last.get((p[2],p[3]))
        if old is not None:
            before=local@old[20:].reshape(4,4)@old[4:20].reshape(4,4)
            uv=(before[:,:2]/before[:,3:4])*[w/2,-h/2]+[w/2-.5,h/2-.5]
            expected[m]=uv-ij[m]
    overlay=(d>0)&(zerr>.001)
    accepted=valid&np.isfinite(expected).all(-1)
    mag=np.linalg.norm(v,axis=-1)
    error=np.linalg.norm(expected-v,axis=-1)
    bad=accepted&(error>.05)
    info=dict(sources={k:sha(folder/f'{frame}.{k}') for k in ('now','prev','depth','pose','tag')},
              count=w*h,D=int((d>0).sum()),V=int(valid.sum()),projected=int((z>0).sum()),
              no_history=not bool(last),outside=int(((z>0)&~valid).sum()),tags=len(current),
              depth_relative=stats(zerr[d>0]),motion=stats(mag[valid]),
              endpoint_px=stats(error[accepted]),mismatch_D=int(overlay.sum()),mismatch_V=int(bad.sum()),
              first=(np.argwhere(overlay|bad)[0][::-1].tolist() if (bad|overlay).any() else None),
              negative={},objects={})
    for k,m in [('level',groups==1),('ball',groups==2),('item',groups>=3)]:
        info['objects'][k]=dict(D=int(m.sum()),V=int((m&valid).sum()),speed=stats(mag[m&valid]),
                           endpoint_px=stats(error[m&accepted]))
    for k,wrong in dict(zero=np.zeros_like(v),sign=-v,swap=v[...,::-1],lag=b[...,1:3],
                        constant=np.mean(v,axis=(0,1)),uv=v/[w,h]).items():
        info['negative'][k]=stats(np.linalg.norm(expected-wrong,axis=-1)[accepted])
    return a,b,info,valid,groups

def cpu(home,x,now,prev,rgb_only=False):
    h,w=x.shape[:2]
    parts=(x,) if rgb_only else (x,now,prev)
    payload=b''.join(a.astype('<f4',copy=False).tobytes() for a in parts)
    data=sp.check_output([home/'cpu',home/'weights.lnr',str(w),str(h)],input=payload,timeout=180)
    out=np.frombuffer(data,'<f4').reshape(x.shape)
    need(np.isfinite(out).all() and out.min()>=0 and out.max()<=1,'CPU range')
    return out

def screen(home,folder,r,im,expected=True,compare=True):
    from gmnet import load,infer
    x,y,z,p=(im[k] for k in 'XYZP')
    h,w=x.shape[:2]
    u=floats(x)
    masks={}
    if expected:
        a,b,geo,valid,groups=read_geo(folder,r['frame'],w,h)
        rgb_only=(home/'weights.lnr').read_bytes()[:4]==b'LNG3'
        ref=cpu(home,u,a,b,rgb_only)
        r['geo']=geo
        masks.update(motion=valid&(np.linalg.norm(a[...,1:3],axis=-1)>.05),
                     ball=(groups==2),stationary=valid&(np.linalg.norm(a[...,1:3],axis=-1)<=.05))
        if compare and not rgb_only:
            v=np.where((a[...,3]>0)[...,None],a[...,1:3],np.nan)
            py=infer(load(home/'weights.lnr'),u,a[...,0],v,b[...,0],a[...,3])
            r['python_cpu']=stats(np.abs(py-ref).ravel())
            tests={}
            for k,t in [('sign',-a[...,1:3]),('lag',b[...,1:3]),('fixed',0)]:
                q=a.copy();q[...,1:3]=t
                if k=='fixed':q[...,0]=1
                alt=cpu(home,u,q,b)
                tests[k]=dict(changes=int((codes(ref)!=codes(alt)).any(-1).sum()),
                         mae=float(np.abs(ref-alt).mean()),max=float(np.abs(ref-alt).max()))
            r['interventions']=tests
    else:ref=u
    diff=np.abs(codes(ref).astype('i2')-y).max(-1)
    r['cpu_code_max']=int(diff.max())
    r['cpu_by_region']=dict(edges=int(max(diff[[0,-1]].max(),diff[:,[0,-1]].max())),
        corners=int(diff[np.ix_([0,h-1],[0,w-1])].max()),tiles=int(max(diff[:,::32].max(),diff[::32].max())),
        center=int(diff[h//4:3*h//4,w//4:3*w//4].max()))
    r['presented']=bool(np.array_equal(z,p))
    r['hud_n']=int((y!=z).any(-1).sum())
    r['visible_center']=int(((x!=y).any(-1)&(y==z).all(-1)&(z==p).all(-1))[h//4:3*h//4,w//4:3*w//4].sum())
    r['valid']=bool(r['visible_center']>=64 if expected else np.array_equal(x,y))
    return masks

def inspect(home,folder,ball):
    log=(folder/'run.log').read_text()
    h=sha(home/'weights.lnr')
    need(('LNR loaded '+h in log and 'LNR evaluated '+h in log and
          'G2 error:' not in log and 'GL llvmpipe' in log),'live identity')
    rows=[]
    trace=proof.rows(folder)
    play=trace[trace['play']==1]
    for i,line in enumerate(play,1):
        f,w,ht,tick,on=(int(line[k]) for k in ('frame','w','h','tick','applied'))
        if not (folder/f'{f}X.rgba').exists():continue
        tags='XYZP'+('DBTU' if (folder/f'{f}D.rgba').exists() else '')
        data={k:(folder/f'{f}{k}.rgba').read_bytes() for k in tags}
        hashes={k:digest(v) for k,v in data.items()}
        im={k:np.frombuffer(data[k],'u1').reshape(ht,w,4)[::-1] for k in 'XYZP'}
        r=dict(frame=f,play=i,tick=tick,active=bool(on),hashes=hashes,
               alpha=bool(np.array_equal(im['X'][...,3],im['Y'][...,3])))
        if 'T' in tags:r['redraw']=hashes['X']==hashes['D']==hashes['B'] and hashes['T']==hashes['U']
        screen(home,folder,r,{k:v[...,:3] for k,v in im.items()},on)
        rows.append(r)
    result=proof.performance(folder)
    result.update(ball=ball,rows=rows,functional_only=True,model=h,binary=sha(home/'neverball'),
        trace=[[int(r[k]) for k in ('frame','tick','play','on','applied','inputs')]+[float(r['ms'])] for r in trace])
    return result

def save(path,data):
    with path.open('xb') as f:f.write(gzip.compress(encode(data),mtime=0))

def run(model,ball='orange',cached=True,out=None,paired_mode=False):
    e=g.components(paired_mode,cached)
    home=e.install(model,(model.parent.name if model.name=='model.lnr' else model.stem))
    info=e.verify(home)
    print('built',info['package'],flush=True)
    report=dict(meta=info['spec'],files=info['files'],package=info['package'],cache=info['cache'],
                script=sha(Path(__file__)),accepted=False)
    if paired_mode:
        from match_game import compare
        report.update(compare(home,model))
    else:
        with tempfile.TemporaryDirectory(dir=WORK) as tmp:
            folder=Path(tmp)/'run'
            with e.g.display(e.g.env(e.SDK,Path(tmp)/'server'),Path(tmp)/'display',800,600) as display:
                g.launch(home,folder,display,'map-easy/easy',ball=ball)
            report.update(inspect(home,folder,ball))
            print(report['counts'],flush=True)
            for r in report['rows']:
                print(r['play'],r['visible_center'],r['cpu_code_max'],r['presented'],r.get('redraw'))
    need(e.verify(home)==info,'changed installation')
    if out:save(out,report)
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',type=Path)
    p.add_argument('out')
    p.add_argument('--ball',default='orange',choices=['orange','basic-ball'])
    p.add_argument('--clean',action='store_true')
    p.add_argument('--paired',action='store_true')
    args=p.parse_args()
    if not args.out.isalnum():raise ValueError('output label')
    run(args.model.resolve(),args.ball,not args.clean,WORK/(args.out+'.json.gz'),args.paired)
