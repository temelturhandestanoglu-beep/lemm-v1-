"""One observed increment on existing single-frame Small panels. No shader, motion or inference."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import PIL
from PIL import Image

HERE = Path(__file__).resolve().parent
PINS = {
    'NORM-PLAN.md': '22d017e1caf817df319bbb518456a01fa61c1032633a596ac8e15371674f4ede',
    'probe.json': 'd876cb2c621a166553d83b74c1c0403391e1c152ffbdf3360c33d8b32598306a',
    '../three/fit.py': '7e018c53d6df9042992caa525f678af732a0a071bda3bd88e5b86cbec34e5c7f',
    '../three/fit.json': 'd71970973a732cffd59605cc633b887f079e6f4bc062f44f4493e54fdf224de0',
    '../../koruma/pins.json': '19c83b4264ec1e6b7647f04cfc72491a30d761da69ab0f7ec846fc4f35cbd49f',
}
STYLES = ('standard','natural','cinematic')
NAMES = ('twice','least','sphere')
SIDES = ('phase0','phase1')
SIZE = 108**2


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def check_parents():
    for name,expected in PINS.items():
        check(sha(HERE/name)==expected,name)
    fit=json.loads((HERE/'../three/fit.json').read_text())
    check((fit['train'],fit['test'])==(96,288),'split')
    check(fit['source']==PINS['../three/fit.py'],'fit source')
    return {k:v['a2']['effect_mse'] for k,v in fit['tiles']}


def read(data,style,pins,test):
    """Do not decode the NVIDIA crop into arrays during estimation."""
    output=[]
    for count in (1,2):
        path=data/f'witcher3_{style}_{count}pass.jpg'
        check(sha(path)==pins[path.name],str(path))
        with Image.open(path) as im:
            check(im.mode=='RGB' and im.size==(5760,1170),'layout')
            def part(i):
                return np.asarray(im.crop((i*1920,192,(i+1)*1920,1152)))
            if count==1:
                output.append(part(0))
            else:
                check(np.array_equal(output[0],part(0)),'different X')
            output.append(part(1))
            if count==2 and test:
                output.append(part(2))
    return output


def windows(data,test,pins):
    for style in STYLES:
        images=read(data,style,pins,test)
        for y in range(8):
            for x in range(16):
                if ((2*y+x)%4!=0)!=test:
                    continue
                s=np.s_[120*y+6:120*y+114,120*x+6:120*x+114]
                yield f'{style}/{y}/{x}',tuple(im[s].astype(np.float64) for im in images)
        del images


def dot(x,y):
    return np.sum(x*y,axis=-1)


def components(z):
    avg=z.mean(axis=-1,keepdims=True)
    return np.broadcast_to(avg,z.shape),z-avg


def design(x,f):
    m=x.mean(axis=-1)/255
    dx=x/255-m[...,None]
    css=dot(dx,dx)
    return np.stack([np.ones_like(m),2*m-1,css/(css+.005),
                     1/np.sqrt(1+dot(f,f)/192)],axis=-1)


def accumulate(gram,z,f,s):
    """Sufficient statistics of the projection in two orthogonal subspaces."""
    d=z.reshape(-1,4)
    for out,a,b in zip(gram,components(f),components(s)):
        out[:4,:4]+=d.T@(dot(a,a).reshape(-1,1)*d)
        out[4,:4]+=dot(a,b).ravel()@d
        out[4,4]+=dot(b,b).sum()


def solve(gram):
    weights=np.zeros((2,4))
    proof=[]
    for k,g in enumerate(gram):
        m,r,e=g[:4,:4],g[4,:4],g[4,4]
        check(np.linalg.eigvalsh(m)[0]>0,'rank')
        w=np.linalg.solve(m,r)
        p=w@m@w
        check(0<p<=e*(1+1e-10),'projection')
        scale=math.sqrt(e/p)
        v=w*scale
        check(math.isclose(v@m@v,e,rel_tol=1.e-11),'energy')
        check(math.isclose(v@r,math.sqrt(e*p),rel_tol=1.e-11),'upper bound')
        proof.append(dict(target_sq=e,projection_sq=p,scale=scale,
                          least_sse=e-p,sphere_sse=2*(e-math.sqrt(e*p))))
        weights[k]=w
    return dict(least=weights,sphere=weights*np.array([a['scale'] for a in proof])[:,None]),proof


def train(data,pins):
    gram=np.zeros((2,2,5,5))
    tiles=[]
    for key,(x,p,q) in windows(data,False,pins):
        tiles.append(key)
        for i,f in enumerate((p-x,q-p)):
            accumulate(gram[i],design(x,f),f,q-x)
    check(len(tiles)==len(set(tiles))==96,'training')
    estimates,proof=zip(*(solve(g) for g in gram))
    return estimates,proof,tiles


def predict(x,f,weights):
    z=design(x,f)
    n,c=components(f)
    ans={'twice':2*f}
    for name,w in weights.items():
        k=z@w.T
        ans[name]=k[...,0,None]*n+k[...,1,None]*c
    return ans


def floor_sq(f,s):
    # An oracle with two free signed scales per RGB pixel. Raw, before clipping.
    error=0.
    for a,b in zip(components(f),components(s)):
        k=np.divide(dot(a,b),dot(a,a),where=dot(a,a)>0,out=np.zeros(a.shape[:-1]))
        r=b-a*k[...,None]
        error+=dot(r,r).sum()
    return float(error)


def chroma(d):
    return d[...,[0,2]]-d[...,1,None]


def output(x,e):
    return np.clip(x+e,0,255)


def stored(y):
    return np.rint((y/255.).astype(np.float16).astype(np.float64)*255.)


def rms2(d):
    return float(np.mean(d*d))


def score(x,q,n2,f,e):
    y=output(x,e)
    err=y-q
    delta=y-x
    expected=q-x
    shadow=x.max(axis=-1)<=48
    return dict(a2=rms2(err),n2=rms2(y-n2),colour=rms2(chroma(err)),effect=rms2(delta),
                target=rms2(expected),raw=rms2(x+e-q),stored=rms2(stored(y)-q),
                edge=(rms2(np.diff(err,axis=0))+rms2(np.diff(err,axis=1)))/2,
                shadow_n=int(shadow.sum()),shadow_sq=float(np.square(err[shadow]).sum()),
                clipped=int(np.any(x+e!=y,axis=-1).sum()),
                too_small=int((4*dot(delta,delta)<dot(expected,expected)).sum()),
                reversed=int((dot(delta,expected)<0).sum()),negative_other=int((dot(e-f,f)<0).sum()),
                peak=float(np.abs(err).max()))


def phase(x,ea,eb):
    a,b=output(x,ea),output(x,eb)
    delta=stored(b)-stored(a)
    return dict(raw=rms2(a-b),rgb=int((np.abs(delta).max(-1)>1).sum()),
                colour=int((np.abs(chroma(delta)).max(-1)>1).sum()))


def summarize(rows):
    def calc(method,side):
        v=[r[side][method] for r in rows]
        keys=('a2','n2','colour','edge','raw','stored','effect','target')
        r={k+'_rms':math.sqrt(sum(a[k] for a in v)/len(v)) for k in keys}
        for k in ('clipped','too_small','reversed','negative_other','shadow_n'):
            r[k]=sum(a[k] for a in v)
        r['shadow_rms']=math.sqrt(sum(a['shadow_sq'] for a in v)/(3*r['shadow_n'])) if r['shadow_n'] else None
        r['peak']=max(a['peak'] for a in v)
        r['worst']=max(rows,key=lambda a:a[side][method]['a2'])['tile']
        r['worse_than_twice']=sum(a['a2']>b[side]['twice']['a2'] for a,b in zip(v,rows))
        return r
    out={'tiles':len(rows),'pixels':len(rows)*SIZE}
    for side in SIDES:
        out[side]={name:calc(name,side) for name in NAMES}
        out[side]['floor_raw_rms']=math.sqrt(sum(r[side]['floor_sq'] for r in rows)/(3*SIZE*len(rows)))
        out[side]['missing_nonzero']=sum(r[side]['missing_nonzero'] for r in rows)
    out['sensitivity']={}
    for name in NAMES:
        a=[r['sensitivity'][name] for r in rows]
        out['sensitivity'][name]=dict(rms=math.sqrt(sum(k['raw'] for k in a)/len(a)),
                                      **{k:sum(t[k] for t in a) for k in ('rgb','colour')})
    out['paired_n2_rms']=math.sqrt(sum(r['paired_n2'] for r in rows)/len(rows))
    return out


def run(data):
    old=check_parents()
    pins=json.loads((HERE/'../../koruma/pins.json').read_text())
    w,proof,training=train(data,pins)
    rows=[]
    for key,(x,p,q,n2) in windows(data,True,pins):
        check(key not in training and rms2(q-x)==old[key],key)
        s=q-x
        row=dict(tile=key,paired_n2=rms2(q-n2))
        methods=[]
        for f,side,param in zip((p-x,q-p),SIDES,w):
            est=predict(x,f,param)
            methods.append(est)
            cur={name:score(x,q,n2,f,e) for name,e in est.items()}
            cur['floor_sq']=floor_sq(f,s)
            cur['missing_nonzero']=int(((dot(f,f)==0)&(dot(s,s)>0)).sum())
            check(all(cur[k]['raw']*3*SIZE+1e-5>=cur['floor_sq'] for k in est),'oracle floor')
            row[side]=cur
        row['sensitivity']={k:phase(x,methods[0][k],methods[1][k]) for k in NAMES}
        rows.append(row)
    check(len(rows)==288 and set(r['tile'] for r in rows)==set(old),'test')
    return dict(sources={**PINS,'normpair.py':sha(HERE/'normpair.py')},
                images={k:v for k,v in pins.items() if k.endswith(('1pass.jpg','2pass.jpg'))},
                numpy=np.__version__,pillow=PIL.__version__,training=training,
                weights=[{k:v.tolist() for k,v in slot.items()} for slot in w],projection=proof,
                total=summarize(rows),styles={t:summarize([r for r in rows if r['tile'].startswith(t+'/')])
                                               for t in STYLES},
                per_tile=[dict(tile=r['tile'],a2_rmse=[[math.sqrt(r[side][k]['a2']) for k in NAMES]
                                                    for side in SIDES]) for r in rows],
                columns=NAMES)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('data',type=Path)
    p.add_argument('--verify',action='store_true')
    args=p.parse_args()
    record=run(args.data)
    text=json.dumps(record,allow_nan=False,sort_keys=True,indent=2)+'\n'
    path=HERE/'normpair.json'
    if args.verify or path.exists():
        check(path.read_text()==text,'result')
    else:
        path.write_text(text)
    print(sha(path))
