"""Analyse private, post-swap evidence without publishing game pixels."""
from pathlib import Path
import hashlib,subprocess,re
import numpy as np

def sha(b):return hashlib.sha256(b).hexdigest()
def floats(x):
    x=x.astype('f')/255
    return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
def codes(x):
    return np.rint(np.where(x<=.0031308,x*12.92,1.055*x**(1/2.4)-.055)*255).clip(0,255).astype('u1')
def load(root,row,c):
    return np.fromfile(root/(str(int(row['frame']))+c+'.rgba'),'u1').reshape(int(row['h']),int(row['w']),4)[::-1,:,:3].copy()
def rows(root):
    return np.atleast_1d(np.genfromtxt(root/'frames.csv',delimiter=',',names=True))
def stats(v):
    return dict(n=len(v),p50=float(np.median(v)),p95=float(np.percentile(v,95)),p99=float(np.percentile(v,99)),max=float(max(v))) if len(v) else None

def performance(root):
    a=rows(root)
    p=a[a['play']==1]
    if not len(p):raise ValueError('no play')
    changes=int(np.count_nonzero(np.diff(p['on'])))
    counts={k:int(v) for k,v in [('present',len(a)),('transition',len(a)-len(p)),('on',p['applied'].sum()),
        ('off',(1-p['on']).sum()),('missed',(p['on']-p['applied']).sum()),('toggles',changes),
        ('reentries',(np.diff(a['play'])>0).sum()),('resizes',(np.diff(a['w'])!=0).sum())]}
    def period(b):
        # Include every active presentation interval in the denominator, credit each tick only once.
        seconds=b['ms'].sum()/1000
        unique=len(np.unique(b['tick'][b['tick']>0]))
        spike=b['ms']>16.667
        edges=np.flatnonzero(np.diff(np.r_[0,spike,0]))
        return dict(seconds=float(seconds),frames=len(b),unique=unique,
            fps=float(unique/seconds) if seconds else None,
            swaps_per_s=float(len(b)/seconds) if seconds else None,frame_ms=stats(b['ms']),
            over=int(spike.sum()),clusters=len(edges)//2,longest=int((edges[1::2]-edges[::2]).max(initial=0)),
            stage_ms={k:stats(b[k][b[k]>=0]) for k in ('cpu','copy','features','compose')})
    log=(root/'run.log').read_text(errors='replace')
    if 'frames ' not in log or 'initMs ' not in log:raise ValueError('incomplete run')
    rss=a['rssKiB']
    return dict(counts=counts,driver=next((l for l in log.splitlines() if ' vsync ' in l),None),
        resolution=[int(p[0]['w']),int(p[0]['h'])],tick=int(p['tick'].max()),inputs=int(a['inputs'].max()),
        x_range=float(np.ptp(p['x'][p['tick']>0])),z_range=float(np.ptp(p['z'][p['tick']>0])),
        init_ms=float(re.search(r'initMs ([.0-9]+)',log)[1]),errors=int(re.search(r'initMs [^ ]+ errors (\d+)',log)[1]),
        rss_KiB=[int(rss[0]),int(np.median(rss)),int(rss.max()),int(rss[-1])],
        minute_rss_KiB=[int(rss[i]) for i in np.searchsorted(a['end'],np.arange(60,a['end'][-1],60))],
        vram=None,input_to_display=None,all_play=period(p),warmup=period(p[:120]),steady=period(p[120:]),
        trace_sha=sha((root/'frames.csv').read_bytes()))

def confirm(root,model,cpu,require=True):
    info=performance(root)
    records=[]
    digest=sha(model.read_bytes())
    read=rows(root)
    frames=[r for r in read if (root/f"{int(r['frame'])}X.rgba").exists()]
    if not frames:raise ValueError('no captures')
    screen_max=0;off_max=0
    states=[]
    for r in frames:
        x,y,z,p=(load(root,r,k) for k in 'XYZP')
        screen_max=max(screen_max,int(abs(z.astype(int)-p).max()))
        on=bool(r['applied'])
        if not states or states[-1]!=on:states.append(on)
        if not on:off_max=max(off_max,int(abs(x.astype(int)-y).max()))
    for on in (0,1):
        subset=[r for r in frames if r['applied']==on]
        if not subset:continue
        for i in sorted({len(subset)//3,len(subset)*2//3,len(subset)-1}):
            r=subset[i]
            x,y,z,p=[load(root,r,k) for k in 'XYZP']
            raw=floats(x)
            h,w=x.shape[:2]
            pred=np.frombuffer(subprocess.check_output([cpu,model,str(w),str(h)],input=raw.tobytes()),'<f4').reshape(x.shape)
            baseline=codes(raw)
            expected=codes(pred)
            remain=(z==y).all(-1)&(x!=y).any(-1)
            record=dict(frame=int(r['frame']),tick=int(r['tick']),active=bool(on),w=w,h=h,history=False,model=digest,
                rgb_sha256={k:sha(t.tobytes()) for k,t in zip('XYZP',(x,y,z,p))},zero_max=int(abs(baseline.astype(int)-x).max()),
                expected_max=int(abs((expected if on else x).astype(int)-y).max()),delta_code=float(abs(x.astype(int)-y).mean()),
                corrected_visible=int(remain.sum()),hud_changed=int(np.any(y!=z,axis=-1).sum()))
            # A 1-pixel LUT cannot account for distinct outputs from identical inputs.
            _,idx=np.unique(x.reshape(-1,3),axis=0,return_inverse=True)
            worst=np.zeros(idx.size,dtype=int);lo=np.full(idx.size,255,dtype=int)
            np.maximum.at(worst,idx.flatten(),y[:,:,1].flatten());np.minimum.at(lo,idx.flatten(),y[:,:,1].flatten())
            record['same_rgb_spread_G']=int((worst-lo).max())
            records.append(record)
    info.update(samples=records,screen_max=screen_max,off_max=off_max,states=states,captures=len(frames))
    if require and (states!=[False,True,False,True] or screen_max or off_max or info['errors'] or
            info['counts']['missed'] or max(info['x_range'],info['z_range'])<.01 or
            any(r['zero_max'] or r['expected_max']>1 or (r['active'] and r['corrected_visible']<64) for r in records)):
        raise ValueError(info)
    return info
