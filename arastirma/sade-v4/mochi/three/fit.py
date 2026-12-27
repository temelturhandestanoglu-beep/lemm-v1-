"""Fit a third AMD evaluation using disjoint spatial samples. Never fit against NGX or V3."""
import json
from pathlib import Path
import sys
import numpy as np
from secant import ROOT, sha, check, PIN, read, boost, l2, summary

STYLES=('standard','natural','cinematic')
METHODS=('average','both','stable')

def training(y,x):return (2*y+x)%4==0

def design(x,a,b):
    # mean and opponent components of both observed increments. All features vanish at a fixed point.
    mu=np.mean(x,axis=-1,keepdims=True)/255.
    css=np.sum((x/255.-mu)**2,axis=-1,keepdims=True)
    rich=css/(css+.005)
    tone=(mu-.5)*2
    def basis(v):
        grey=np.mean(v,axis=-1,keepdims=True)
        color=v-grey
        neutral=np.broadcast_to(grey,v.shape)
        soft=1./np.sqrt(1.+np.sum(v*v,axis=-1,keepdims=True)/192.)
        return np.stack([neutral,neutral*tone,neutral*rich,neutral*soft,
                         color,color*tone,color*rich,color*soft],axis=-1)
    return np.concatenate([basis((a+b)*.5),basis((b-a)*.5)],axis=-1)

def arrays(images,y,x):
    sl=np.s_[120*y+5:120*y+115,120*x+5:120*x+115]
    return tuple(images[k][sl].astype(np.float64) for k in ('x','a1','a2','a3','n3'))

def train(data,pins):
    xx=np.zeros((16,16))
    xy=np.zeros(16)
    n=0
    for style in STYLES:
        images=read(data,style,pins)
        for y in range(8):
            for x in range(16):
                if not training(y,x):continue
                a,p,q,target,_=arrays(images,y,x)
                f=design(a,p-a,q-p)[1:-1,1:-1].reshape(-1,16)
                xx+=f.T@f
                xy+=f.T@(target-q)[1:-1,1:-1].reshape(-1)
                n+=len(f)
    check(n==3*32*108*108*3)
    out={}
    for name in METHODS:
        width=8 if name=='average' else 16
        reg=.001*n*np.eye(width)
        if name=='stable':reg[8:,8:]+=4.*xx[8:,8:]
        z=np.zeros(16)
        z[:width]=np.linalg.solve(xx[:width,:width]+reg,xy[:width])
        out[name]=np.round(z,9)
    return out

def evaluate(x,p,q,a3,n3,weights):
    f=design(x,p-x,q-p)
    raw={'v3_formula':q+255*boost(x/255,p/255,q/255),'a3':a3,'a2':q}
    raw.update({k:q+f@v for k,v in weights.items()})
    r={}
    for k,image in raw.items():
        i=np.s_[1:-1,1:-1]
        z=np.clip(image[i],0.,255.)
        d=z-n3[i]
        row={'n3_mse':l2(d),'a3_mse':l2(z-a3[i]),'n3_mae':float(np.mean(np.abs(d))),
             'effect_mse':l2(z-x[i]),'chroma_mse':l2(d[...,(0,2)]-d[...,1,None]),
             'grad_mse':.5*(l2(np.diff(d,axis=0))+l2(np.diff(d,axis=1))),
             'clip':int(np.any(z!=image[i],axis=-1).sum()),'worst_abs':float(np.max(np.abs(d)))}
        if k in weights:
            # Swap a,b at fixed q. Only the antisymmetric component changes sign.
            reverse=image[i]-2.*(f[i][...,8:]@weights[k][8:])
            row['swap_mse']=l2(np.clip(reverse,0.,255.)-z)
        r[k]=row
    return r

def study(data):
    manifest=ROOT/'koruma/pins.json'
    check(sha(manifest)==PIN and sha(ROOT/'koruma/quiet/quiet.py')=='93c50133ee15dbc25963fd0f97ed52e8e721f2095c2eb486167ad6e7569f3558')
    pins=json.loads(manifest.read_text())
    weights=train(data,pins)
    rows=[]
    by={}
    for style in STYLES:
        images=read(data,style,pins)
        sub=[]
        for y in range(8):
            for x in range(16):
                if training(y,x):continue
                sub.append([f'{style}/{y}/{x}',evaluate(*arrays(images,y,x),weights)])
        by[style]=summary(sub)
        rows+=sub
    check(len(rows)==288)
    return dict(train=96,test=288,source=sha(Path(__file__)),base=sha(Path(__file__).with_name('secant.py')),
                coefficients={k:v.tolist() for k,v in weights.items()},overall=summary(rows),styles=by,tiles=rows)

if __name__=='__main__':
    report=study(Path(sys.argv[1]))
    out=Path(sys.argv[2])
    text=json.dumps(report,allow_nan=False,sort_keys=True,separators=(',',':'))+'\n'
    if out.exists():check(out.read_text()==text)
    else:out.write_text(text)
    for k,m in report['overall'].items():
        print(k,m['n3_rms'],m['a3_rms'],m['effect_rms'],m['worse_n3'],m.get('swap_rms'))
