"""P17 live. All controls including P20 see its actual, same-frame pre-HUD X."""
from pathlib import Path
import argparse,gzip,json,tempfile,shutil
import numpy as np
import torch,fast,spatial
from identity import sha,digest,encode
from screen import acquire as a,paired as p
from game.proof import codes,floats
from client import exclusive
from wide import learn

GATE='a2ff3ca674705d648f36695b5bb25f9052af020db44971015ec189a2573073ef'
BODY='3b8da5b4f8059a6e1ecc0540f69656dd52842756b317dff556f1eb86985dfafb'
WORK=learn.WORK/'wide'


def require(ok,label):
    if not ok:raise ValueError(label)


def calibration(path):
    require(sha(path)==GATE,'gate pin')
    g=json.loads(path.read_bytes())
    require(g['recipe']['body']==sha(learn.P17)==BODY,'P17 pin')
    require(g['recipe']['source']==sha(learn.__file__),'learn pin')
    require(g['recipe']['features']==sha(learn.HERE/'multiscale.py'),'features pin')
    return g['weights']


@torch.no_grad()
def predictions(net,x,coeffs):
    # The saved API returns N,H,W,C. Compare the direct formula to that call.
    pred=learn.predict(net,x[None],coeffs)[0]
    q,local,d=learn.parts(net,x[None])
    w=(q@q.new_tensor(coeffs)).clip(0,1)
    def out(v):return (local+(v*d)[...,None]).clamp(0,1).numpy()[0]
    require(np.array_equal(pred,out(w)),'P20 formula')
    return dict(p20=pred,mean=out(w.mean()),full=out(1.),p17_py=out(0.)),w[0].numpy()


def score(home,b,net,coeffs,ref,r,im):
    x=floats(im['X'])
    vs,w=predictions(net,x,coeffs)
    vs['F']=spatial.predict(ref,x[None])[0]
    for k in ('r42','r52','p17'):
        cpu,key=('cpu','Y') if k=='p17' else ('cpu17',k)
        vs[k]=p.invoke([home/cpu,b.MODELS[key],'320','180'],x).reshape(x.shape)
    require(all(np.isfinite(v).all() and 0<=v.min()<=v.max()<=1 for v in vs.values()),'range')
    delta=np.abs(vs['p17']-vs['p17_py'])
    r['cpu_diff']=dict(max=float(delta.max()),p99=float(np.quantile(delta,.99)))
    require(r['cpu_diff']['max']<=5e-5 and r['cpu_diff']['p99']<=1e-5,'P17 parity')
    rgb={k:codes(v) for k,v in vs.items()}
    rgb.update(X=im['X'],live=im['Y'])
    r['cpu_code_max']=int(abs(im['Y'].astype('i2')-rgb['p17']).max())
    r['presented']=bool(np.array_equal(im['P'],im['Z']))
    on=(im['X']!=im['Y']).any(2)&(im['Y']==im['Z']).all(2)
    r['visible_center']=int(on[45:135,80:240].sum())
    r['valid']=r['visible_center']>=64
    p.validate(r)
    r['outputs']={k:digest(v.tobytes()) for k,v in rgb.items()}
    r['gate']=p.distribution(w)
    r['changed']={k:p.avg((v!=rgb['p20']).any(2)) for k,v in rgb.items()}
    t,l=(floats(im[k]).reshape(180,2,320,2,3).mean((1,3)) for k in 'TL')
    n=floats(im['N'])
    cap=lambda z:abs(z).max(-1)
    lit=(cap(t-l)>=.01)&(cap(l-x)<=.01)&(cap(t-n)<=.01)
    neutral=(cap(n-x)==0)&(cap(t-l)==0)
    r['n']={'lit':int(lit.sum()),'neutral':int(neutral.sum())}
    if r['lighting']=='single':require(lit.any() and neutral.any(),'light support')
    targets=dict(T=t,L=l,N=n)
    r['metrics']={k+'_'+j:p.avg(abs(floats(v)-target)) for k,v in rgb.items() for j,target in targets.items()}
    for k,v in rgb.items():
        diff=abs(floats(v)-t)
        if lit.any():r['metrics'][k+'_lit']=p.avg(diff[lit])
        if neutral.any():r['metrics'][k+'_neutral']=p.avg(diff[neutral])
    r['effect']={k:p.direction(floats(rgb['p20']),floats(rgb[k]),t) for k in ('X','p17','mean')}
    return r


def aggregate(rows):
    require(len(rows)==18 and all(r['valid'] for r in rows),'incomplete')
    s=p.summary(rows)
    decisions={}
    for key in ('p17','p20','mean','full'):
        d={k:dict(v,Y_T=v[key+'_T'],Y_L=v[key+'_L']) for k,v in s.items()}
        decisions[key]=p.thresholds(d)
    return s,decisions


def run(gate,out):
    torch.set_num_threads(1)
    WORK.mkdir(exist_ok=True,parents=True)
    require(out.parent.resolve()==WORK.resolve() and not out.exists() and not out.is_symlink(),'private output')
    require(shutil.disk_usage(WORK).free>=48*1024**2,'low space')
    coeffs=calibration(gate)
    net=learn.load(learn.P17)
    rows=[]
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        home=Path(d)
        b=a.build(home,learn.P17,'p17')
        ref=fast.decode(b.MODELS['F'].read_bytes())
        print('built',flush=True)
        for both in (False,True):
            for level in a.STANDARD:
                with tempfile.TemporaryDirectory(dir=home) as tmp:
                    folder=Path(tmp)
                    with exclusive(timeout=480):
                        with a.base.g.display(a.base.g.env(a.base.SDK,folder/'server'),folder/'display',800,600) as display:
                            b.launch(home,folder,display,level,both)
                    require(all(sha(model)==b.PINS[k] for k,model in b.MODELS.items()),'model changed')
                    for row in a.capture(folder,b,level,both):
                        rows.append(score(home,b,net,coeffs,ref,row,a.images(folder,row)))
                    print(level,len(rows),flush=True)
    require(calibration(gate)==coeffs,'gate changed')
    s,limits=aggregate(rows)
    doc=dict(meta=b.meta,rows=rows,summary=s,limits=limits,gate=GATE,source=sha(__file__),
        open_development=True,live='p17',p20_live=False,acceptance=False)
    with out.open('xb') as f:f.write(gzip.compress(encode(doc),mtime=0))
    print(limits,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('gate',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    run(args.gate,args.out)
