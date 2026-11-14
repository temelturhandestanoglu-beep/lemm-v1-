"""Experimental output correction. Reads endpoints and engine guides only. Geometry is used exclusively by the scorer."""
import argparse
from pathlib import Path
import numpy as np

p=argparse.ArgumentParser()
p.add_argument('--input',type=Path,required=True);p.add_argument('--rgb',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--t',type=float,required=True)
a=p.parse_args();w,h=1920,1080
raw=np.fromfile(a.rgb,dtype=np.uint8).reshape(h,w,4)
def load(name,dtype,channels):return np.fromfile(a.input/name,dtype=dtype).reshape(h,w,channels)
rgb=[load(f'color{i}.bin',np.uint8,4) for i in (0,1)]
z=[load(f'depth{i}.bin',np.float32,1)[:,:,0] for i in (0,1)]
flow=[load(f,np.float16,2).astype(np.float32)*[w,h] for f in ('motion0.bin','motion10.bin')]
yy,xx=np.indices((h,w),dtype=np.int32)
def project(i):
    # Push samples, reject subpixel interpolation and ambiguous multiple source owners.
    delta=(a.t-i)*(-flow[i]);x=xx+delta[:,:,0];y=yy+delta[:,:,1]
    ix=np.rint(x).astype(np.int32);iy=np.rint(y).astype(np.int32)
    fine=(np.abs(x-ix)<.05)&(np.abs(y-iy)<.05)&(ix>=0)&(ix<w)&(iy>=0)&(iy<h)&np.isfinite(z[i])
    tgt=iy[fine]*w+ix[fine];src=np.flatnonzero(fine);n=np.bincount(tgt,minlength=w*h)
    idx=np.zeros(w*h,np.int32);idx[tgt]=src
    return idx.reshape(h,w),(n==1).reshape(h,w)
j0,v0=project(0);j1,v1=project(1)
x0,y0=j0%w,j0//w;x1,y1=j1%w,j1//w
f0,f1=flow[0][y0,x0],flow[1][y1,x1]
c0,c1=rgb[0][y0,x0],rgb[1][y1,x1]
agree=v0&v1&(np.max(np.abs(f0-f1),axis=-1)<.15)&(np.abs(z[0][y0,x0]-z[1][y1,x1])<1.e-5)
agree &= (np.abs(x1+f1[:,:,0]-x0)<.15)&(np.abs(y1+f1[:,:,1]-y0)<.15)
agree &= np.all(c0==c1,axis=-1)
corrected=raw.copy()
corrected[agree,:3]=c0[agree,:3]
corrected.tofile(a.out)
print(f'covered={agree.sum()} changed_pixels={(np.any(corrected!=raw,axis=2)).sum()}')
