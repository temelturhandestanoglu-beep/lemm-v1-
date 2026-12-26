"""Check the activated settled display calculation, not a full RenoDX execution."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import argparse, numpy as np, json, sys, hashlib
import model
from quiet.quiet import boost, cross
from PIL import Image
HERE=Path(__file__).resolve().parent
def region(z):
    i,j=np.indices((8,16))
    return z[:960].reshape(8,120,16,120,3).swapaxes(1,2)[:,:,6:114,6:114][(j+2*i)%4==3]
def read(d,style):
    pins=json.loads((HERE/'pins.json').read_text())
    orig=[];a=[];n=[]
    for k in (1,2,3):
        f=d/f'witcher3_{style}_{k}pass.jpg'
        assert hashlib.sha256(f.read_bytes()).hexdigest()==pins[f.name]
        with Image.open(f) as im:
            assert im.mode=='RGB' and im.size==(5760,1170)
            p1,p2,p3=np.split(np.array(im)[192:],3,axis=1)
        orig.append(p1);a.append(p2/255.);n.append(p3/255.)
    assert all(np.array_equal(x,orig[0]) for x in orig)
    return orig[0]/255.,a[0],a[1],n[0],n[2]
def metric(z,target):return np.sqrt(np.mean(((region(z)-region(target))*255)**2,axis=(1,2,3)))
def score(y,n1,n3,base):
    r=metric(y,n3)
    assert len(r)==32
    return dict(N1=float(np.sqrt(np.mean(metric(y,n1)**2))),N3=float(np.sqrt(np.mean(r**2))),
                worse=int((r>metric(base,n3)+1e-10).sum()))
def study(style,d):
    x,a,b,n1,n3=read(d,style)
    u=boost(x,a,b);orig=cross(x,a,b,u)
    ret={'V3':score(b+u,n1,n3,b+u),'four':score(orig,n1,n3,b+u)}
    ret['reduction_pct']=100*(1-ret['four']['N3']/ret['V3']['N3'])
    diff={};count={};ties={}
    # Evaluate in strips with an exact one-row halo. No tile seam is scored.
    for i in range(0,len(x),112):
        l=max(0,i-1); r=min(len(x),i+113); idx=slice(l,r)
        at=slice(i-l,i-l+min(112,len(x)-i))
        q=b[idx]-a[idx];p=a[idx]-x[idx];z=np.zeros(p.shape[:2])
        for s in (0,1):
            args=(x[idx],a[idx],b[idx],u[idx],s,(p,q)[1-s],(p,q)[s],z+1,z,np.stack([z,z],-1))
            yh=model.all_four(*args)[1:]+[model.center(*args),model.blend(*args)]
            for label,y in zip(('raw','risk','calm','both','center','blend'),yh):
                key=label+'_'+str(s)
                delta=float(abs(y[at]-orig[idx][at]).max()*255)
                diff[key]=max(diff.get(key,0.),delta)
                assert delta<1e-10,delta
                pre=orig[idx][at]*255
                miss=np.rint(y[at]*255)!=np.rint(pre)
                count[key]=count.get(key,0)+int(miss.sum())
                assert np.all(np.abs(pre[miss]%1-.5)<1e-9)
                assert not miss.any()
                ties[key]=ties.get(key,0)+int(np.any(miss,axis=2).sum())
    ret['half_tie_pixel_count']=ties
    ret['half_tie_channel_count']=count
    ret['max_abs_delta_vs_original_four_codes']=diff
    print(style,ret['V3'],ret['four'],round(ret['reduction_pct'],4),max(diff.values()),flush=True)
    return ret
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('data',type=Path);ap.add_argument('--out',type=Path,default=Path('settled.json'))
    opt=ap.parse_args()
    out={s:study(s,opt.data) for s in ('standard','natural','cinematic')}
    opt.out.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
