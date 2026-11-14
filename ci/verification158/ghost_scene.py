"""Controlled two-frame 1080p input for the ANR kit; compare against the exact intermediate image."""
from pathlib import Path
import argparse,shutil,json,struct
import numpy as np
p=argparse.ArgumentParser();p.add_argument('action',choices=['inspect','make','score']);p.add_argument('--case',choices=['static','slow','fast','fast-hud','no-motion'],default='static');p.add_argument('--out')
a=p.parse_args();root=Path('inputs/timing-1080p');src=Path('inputs/synth-'+a.case)
w,h=1920,1080;xx=np.arange(w)[None,:];yy=np.arange(h)[:,None]
if a.action=='inspect':
    for f in sorted(root.glob('*.bin')):
        if f.stat().st_size<500:
            b=f.read_bytes();print(f.name,'words',list(struct.unpack('<'+'I'*(len(b)//4),b)),'float',[round(v,5) for v in struct.unpack('<'+'f'*(len(b)//4),b)])
        elif 'motion' in f.name or 'depth' in f.name or 'color' in f.name:
            v=np.fromfile(f,np.float16 if 'motion' in f.name else (np.float32 if 'depth' in f.name else np.uint8))
            finite=v[np.isfinite(v)];print(f.name,'dtype',v.dtype,'range',np.percentile(finite,[0,10,50,90,100]).tolist())
    raise SystemExit()
dx={'static':0,'slow':4,'fast':24,'fast-hud':24,'no-motion':24}[a.case]
def frame(t):
    x0=int(720+dx*t);obj=(xx>=x0)&(xx<x0+220)&(yy>=380)&(yy<700)
    bg=(35+(xx//11+yy//13)%2*27).astype(np.uint8)
    val=np.where(obj,174+((xx-x0)//7+yy//7)%2*37,bg).astype(np.uint8)
    if a.case=='fast-hud':val=np.where(((abs(xx-840)<=2)&(abs(yy-535)<30))|((abs(xx-840)<30)&(abs(yy-535)<=2)),245,val)
    color=np.stack([val,val,val,np.full_like(val,255)],axis=-1).astype(np.uint8)
    return obj,color
if a.action=='make':
    shutil.copytree(root,src)
    for f in (0,1):
        obj,col=frame(f)
        for n in ('color','backbuffer'):col.tofile(src/f'{n}{f}.bin')
        sample=np.fromfile(root/f'depth{f}.bin',np.float32)
        # Use the fixture's native range. Fixed foreground and background depths.
        d=np.where(obj,.8,.2).astype(np.float32)
        d.tofile(src/f'depth{f}.bin')
        motion=np.zeros((h,w,2),np.float16)
        if a.case!='no-motion':motion[:,:,0][obj]=-dx
        motion.tofile(src/('motion0.bin' if f==0 else 'motion10.bin'))
else:
    output=np.fromfile(a.out,np.uint8)
    if output.size!=w*h*4:raise ValueError('unexpected output length')
    rgb=output.reshape(h,w,4)[:,:,:3].astype(float)
    expected=frame(.5)[1][:,:,:3].astype(float);base0=frame(0)[1][:,:,:3].astype(float);base1=frame(1)[1][:,:,:3].astype(float)
    edge=((abs(xx-(720+dx*.5))<32)|(abs(xx-(940+dx*.5))<32))&(yy>=380)&(yy<700)
    channel_error=np.mean(abs(rgb-expected),axis=2)
    print(json.dumps(dict(case=a.case,step_px=dx,bytes=int(output.size),edge_pixels=int(edge.sum()),
        mae=float(channel_error.mean()),edge_mae=float(channel_error[edge].mean()),edge_over_20=int(np.sum((channel_error>20)&edge)),
        edge_endpoint0_mae=float(np.abs(base0-expected)[edge].mean()),edge_endpoint1_mae=float(np.abs(base1-expected)[edge].mean()),
        identical_previous=bool(np.array_equal(rgb,base0)),identical_current=bool(np.array_equal(rgb,base1)),
        span=[float(rgb.min()),float(rgb.max())])))
