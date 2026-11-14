"""Controlled two-frame 1080p input for the ANR kit; compare against the exact intermediate image."""
from pathlib import Path
import argparse,shutil,json,struct
import numpy as np
p=argparse.ArgumentParser();p.add_argument('action',choices=['inspect','make','score']);p.add_argument('--case',choices=['static','slow','fast','fast-hud','split-hud','split-hud-soft','split-hud-move','no-motion','thin','flash','stripe','smoke'],default='static');p.add_argument('--out');p.add_argument('--t',type=float,default=.5);p.add_argument('--dx',type=int);p.add_argument('--motion-mode',choices=['normal','opposite','zero'],default='normal')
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
dx=a.dx if a.dx is not None else {'static':0,'slow':4,'fast':24,'fast-hud':24,'no-motion':24}[a.case]
def frame(t, include_hud=True):
    x0=int(np.floor(720+dx*t+.5));width=3 if a.case=='thin' else 220;obj=(xx>=x0)&(xx<x0+width)&(yy>=380)&(yy<700)
    bg=(35+(xx//11+yy//13)%2*27).astype(np.uint8)
    val=np.where(obj,174+((xx-x0)//7+yy//7)%2*37,bg).astype(np.uint8)
    if a.case=='stripe':val=np.where(obj,np.where((xx-x0)%8<4,225,35),np.where(xx%8<4,215,25))
    if a.case=='flash' and t>=.5 and t<1.:val=np.minimum(255,val.astype(int)+95)
    if a.case=='smoke':
        alpha=np.maximum(0,1-np.abs(xx-(855+40*t))/80)*np.maximum(0,1-np.abs(yy-520)/150)
        val=np.rint(val*(1-alpha*.6)+195*alpha*.6)
    if include_hud and (a.case=='fast-hud' or a.case.startswith('split-hud')):
        center=840+int(8*t) if a.case=='split-hud-move' else 840
        mask=((abs(xx-center)<=2)&(abs(yy-535)<30))|((abs(xx-center)<30)&(abs(yy-535)<=2))
        alpha=.45 if a.case=='split-hud-soft' else 1.
        val=np.where(mask,np.rint((1-alpha)*val+alpha*245),val)
    color=np.stack([val,val,val,np.full_like(val,255)],axis=-1).astype(np.uint8)
    return obj,color
if a.action=='make':
    shutil.copytree(root,src,dirs_exist_ok=True)
    for meta in ('frame.bin','frame0.bin'):
        b=bytearray((src/meta).read_bytes());assert len(b)==204
        assert struct.unpack_from('<4I',b,36)==(w,h,w,h)
        neutral=np.eye(4,dtype='<f4').tobytes()
        b[76:140]=neutral;b[140:204]=neutral
        (src/meta).write_bytes(b)
    for f in (0,1):
        obj,col=frame(f)
        col.tofile(src/f'backbuffer{f}.bin')
        scene_color=frame(f, include_hud=False)[1] if a.case.startswith('split-hud') else col
        scene_color.tofile(src/f'color{f}.bin')
        
        # Use the fixture's native range. Fixed foreground and background depths.
        d=np.where(obj,.94,.99).astype(np.float32)
        d.tofile(src/f'depth{f}.bin')
        motion=np.zeros((h,w,2),np.float16)
        if a.case!='no-motion' and a.motion_mode!='zero':motion[:,:,0][obj]=(-dx if a.motion_mode=='normal' else dx)/float(w)
        motion.tofile(src/('motion0.bin' if f==0 else 'motion10.bin'))
else:
    output=np.fromfile(a.out,np.uint8)
    if output.size!=w*h*4:raise ValueError('unexpected output length')
    rgb=output.reshape(h,w,4)[:,:,:3].astype(float)
    expected=frame(a.t)[1][:,:,:3].astype(float);base0=frame(0)[1][:,:,:3].astype(float);base1=frame(1)[1][:,:,:3].astype(float)
    edge=((abs(xx-(720+dx*a.t))<32)|(abs(xx-(720+(3 if a.case=='thin' else 220)+dx*a.t))<32))&(yy>=380)&(yy<700)
    channel_error=np.mean(abs(rgb-expected),axis=2)
    obj0,_=frame(0);obj1,_=frame(1);objt,_=frame(a.t)
    reveal=obj0&~objt;entrant=objt&~obj0;hud=((abs(xx-840)<=2)&(abs(yy-535)<30))|((abs(xx-840)<30)&(abs(yy-535)<=2))
    def region(mask):
        return float(channel_error[mask].mean()) if mask.any() else None
    print(json.dumps(dict(case=a.case,step_px=dx,t=a.t,motion_mode=a.motion_mode,reveal_mae=region(reveal),entrant_mae=region(entrant),hud_mae=region(hud),bytes=int(output.size),edge_pixels=int(edge.sum()),
        mae=float(channel_error.mean()),edge_mae=float(channel_error[edge].mean()),edge_over_20=int(np.sum((channel_error>20)&edge)),
        edge_endpoint0_mae=float(np.abs(base0-expected)[edge].mean()),edge_endpoint1_mae=float(np.abs(base1-expected)[edge].mean()),
        identical_previous=bool(np.array_equal(rgb,base0)),identical_current=bool(np.array_equal(rgb,base1)),
        span=[float(rgb.min()),float(rgb.max())])))
