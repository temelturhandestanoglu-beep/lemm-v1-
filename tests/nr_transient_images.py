"""Synthetic image regression: old histogram reference + actual C++/HLSL policy.
This does not run GPU shaders or establish a game's visual quality.
"""
from pathlib import Path
import ctypes
import json
import subprocess
import tempfile
import numpy as np

root=Path(__file__).resolve().parents[1]
kernel=np.array([.0088122291,.027143577,.065114059,.12164907,.17699835,.20056541,
                 .17699835,.12164907,.065114059,.027143577,.0088122291])

def hist(image):
    bins=np.clip((np.log2(np.maximum(image,1e-6))+9)*255/9,0,255).astype(int)
    counts=np.bincount(bins.ravel(),minlength=256)
    return np.convolve(np.pad(counts,5,mode='edge'),kernel,mode='valid')+1

def original_score(a,b):
    all_tiles=[]
    for tile in range(9):
        y,x=divmod(tile,3); old=hist(a[y*48:(y+1)*48,x*48:(x+1)*48]);old/=old.sum()
        current=hist(b[y*48:(y+1)*48,x*48:(x+1)*48]); shifts=[]
        for shift in range(-48,49):
            indices=np.arange(256)+shift
            new=np.where((indices<0)|(indices>255),1,current[np.clip(indices,0,255)])
            new/=new.sum()
            d=np.sum((new-old)*np.log(new/old))
            # GPU accumulates a fixed-point sum across9 tiles.
            shifts.append(int((1-np.exp(-abs(d)))/9*1e6)/1e6)
        all_tiles.append(shifts)
    return float(np.min(np.sum(all_tiles,axis=0)))

def moments(a,b):
    valid=np.isfinite(a)&np.isfinite(b)&(a>=0)&(a<=4)&(b>=0)&(b<=4)
    a=np.where(valid,a,0).astype(np.float32);b=np.where(valid,b,0).astype(np.float32)
    values=np.stack([a,b,a*a,b*b,a*b,~valid],axis=-1).astype(np.float32)
    values[:,:5]/=256
    for stride in [128,64,32,16,8,4,2,1]: values[:stride]+=values[stride:stride*2]
    return values[0]

with tempfile.TemporaryDirectory() as directory:
    p=Path(directory)
    policy=root/'OptiScaler/legacy_motion/motion/SceneTransientPolicy.hlsli'
    (p/'policy.cpp').write_text('#include "'+str(policy)+'"\nextern "C" int stable(float a,float b,float aa,float bb,float ab,float bad) { return NrTransientStable(a,b,aa,bb,ab,bad); }\nextern "C" int suppress(unsigned n,int globalFit,int previous) {return NrTransientSuppress(n,globalFit,previous);}\n')
    subprocess.run(['g++','-std=c++20','-O2','-shared','-fPIC',str(p/'policy.cpp'),'-o',str(p/'policy.so')],check=True)
    lib=ctypes.CDLL(str(p/'policy.so'));lib.stable.argtypes=[ctypes.c_float]*6
    lib.suppress.argtypes=[ctypes.c_uint,ctypes.c_int,ctypes.c_int]
    def guard(a,b):
        tiles=[]
        for tile in range(9):
            y,x=divmod(tile,3)
            # Exact sample positions of shader on144x144:16centres per48px tile.
            xy=np.arange(16)*3+1
            aa=a[np.ix_(y*48+xy,x*48+xy)].ravel();bb=b[np.ix_(y*48+xy,x*48+xy)].ravel()
            tiles.append(moments(aa,bb))
        supported=sum(bool(lib.stable(*m)) for m in tiles)
        global_m=np.zeros(6,dtype=np.float32)
        for m in tiles: global_m+=m/np.array([9,9,9,9,9,1],dtype=np.float32)
        return bool(lib.suppress(supported,lib.stable(*global_m),1))
    rng=np.random.default_rng(1234);base=.02+.35*rng.random((144,144))
    results=[]
    for transmission in [.3,.5,.7]:
        fog=transmission*base+(1-transmission)*.8
        score=original_score(base,fog)
        assert score>.45,'baseline must reproduce false histogram cut'
        assert guard(base,fog),'spatially unchanged fog should retain continuity'
        results.append({'case':'affine fog','transmission':transmission,'original_divergence':score,'original_cut':True,'guarded_cut':False})
    hard=.55+.4*rng.random(base.shape)
    assert original_score(base,hard)>.45 and not guard(base,hard)
    results.append({'case':'unrelated bright scene','original_divergence':original_score(base,hard),'guarded_cut':True})
    for image in [np.full_like(base,.8),np.full_like(base,1),1-base,np.roll(base,12,axis=1),np.full_like(base,np.nan)]:
        assert not guard(base,image),'unproven correspondence must preserve cut'
    # Unrelated spatial contents, including a similar histogram, cannot veto cuts.
    for _ in range(1000): assert not guard(base,.1+.8*rng.random(base.shape))
    # Small measurement noise must not destroy a strong affine correspondence.
    for _ in range(100):
        b=.5*base+.4+rng.normal(0,.001,base.shape)
        assert guard(base,b)
    print(json.dumps({'gpu_executed':False,'images':results,'negative_cases':1005,'noisy_affine_cases':100},indent=2))
