"""Experiment only. Reproject moving surfaces on which both independent guides and the two endpoint colors agree."""
import argparse
import json
from pathlib import Path
import numpy as np

p=argparse.ArgumentParser()
p.add_argument('input',type=Path)
p.add_argument('generated',type=Path)
p.add_argument('out',type=Path)
p.add_argument('truth',type=Path)
p.add_argument('--depth-inverted',action='store_true')
args=p.parse_args()
h,w=1080,1920
def read(name,dtype):
    return np.fromfile(args.input/name,dtype)
def channels(words):
    return np.stack([(words>>s)&1023 for s in (0,10,20)],axis=-1).astype(np.int32)
def normalised_depth(i):
    z=read('depth'+str(i)+'.bin','<f4')
    return -z if args.depth_inverted else z
def project(i):
    flow=read('motion0.bin' if i==0 else 'motion10.bin','<f2').reshape(-1,2).astype(np.float32)*np.array([w,h],np.float32)
    z=normalised_depth(i)
    at=np.arange(w*h)
    y,x=np.divmod(at,w)
    posx=x-(0.5-i)*flow[:,0];posy=y-(0.5-i)*flow[:,1]
    tx=np.rint(posx).astype(np.int32);ty=np.rint(posy).astype(np.int32)
    valid=(tx>=0)&(tx<w)&(ty>=0)&(ty<h)&(np.abs(posx-tx)<.05)&(np.abs(posy-ty)<.05)&np.isfinite(z)
    src=at[valid]; dst=(ty[valid]*w+tx[valid])
    nearest=np.full(w*h,np.inf,dtype=np.float32)
    np.minimum.at(nearest,dst,z[src])
    visible=z[src]==nearest[dst]
    dst,src=dst[visible],src[visible]
    count=np.bincount(dst,minlength=w*h)
    ids=np.zeros(w*h,dtype=np.int32);ids[dst]=src
    return ids,count==1,flow,z
i0,v0,f0,z0=project(0);i1,v1,f1,z1=project(1)
x0,y0=i0%w,i0//w;x1,y1=i1%w,i1//w
m0,m1=f0[i0],f1[i1]
eligible=v0&v1&(np.max(abs(m1-m0),axis=1)<.12)&(abs(z0[i0]-z1[i1])<1e-5)&(abs(x1+m1[:,0]-x0)<.1)&(abs(y1+m1[:,1]-y0)<.1)
eligible &= np.max(abs(m1),axis=1)>=1
c0=read('color0.bin','<u4')[i0];c1=read('color1.bin','<u4')[i1]
eligible &= c0==c1
base=np.fromfile(args.generated,'<u4')
out=base.copy();out[eligible]=(base[eligible]&np.uint32(3<<30))|(c0[eligible]&np.uint32((1<<30)-1))
out.tofile(args.out)
ref=np.fromfile(args.truth,'<u4')
b,c,t=map(channels,(base,out,ref))
def compare(target):
    before=np.abs(target-b).sum(1)
    after=np.abs(target-c).sum(1)
    return dict(degraded=int((after>before).sum()),improved=int((after<before).sum()),before=float(before.mean()*255/3069),after=float(after.mean()*255/3069))
print(json.dumps(dict(eligible=int(eligible.sum()),changed=int((base!=out).sum()),observed=compare(t),unseen_brighter=compare(np.minimum(1023,t+256)),unseen_darker=compare(np.maximum(0,t-256)))),flush=True)
