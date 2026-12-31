"""CPU and front-buffer diagnostics, only for this game's WGL surface."""
from array import array
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess


def require(value, message):
    if not value:
        raise ValueError(message)


def percentile(values, quantile):
    data=sorted(values)
    where=(len(data)-1)*quantile
    idx=int(where)
    return data[idx]+(where-idx)*(data[min(idx+1,len(data)-1)]-data[idx])


def summary(samples):
    return dict(n=len(samples),median=statistics.median(samples),p95=percentile(samples,.95),
                p99=percentile(samples,.99),maximum=max(samples)) if samples else None


def analyze(folder, spec, route):
    text=(folder/'run.log').read_text('utf8',errors='replace')
    tag=f"LNR loaded {spec['sha256']} {spec['name']} {spec['width']} {spec['params']}"
    require(tag in text and 'G2 error:' not in text, 'Pinned renderer unavailable, inspect run.log')
    with (folder/'frames.csv').open('r',newline='',encoding='ascii') as f:
        frames=[{k:float(v) for k,v in row.items()} for row in csv.DictReader(f)]
    require(frames and all(math.isfinite(v) for row in frames for v in row.values()), 'Incomplete trace')
    play=[r for r in frames if r['play']]
    require(play and all(r['on']==r['applied'] for r in play), 'No gameplay or missed correction')
    require(all(int(r['frame'])==j for j,r in enumerate(frames,1)), 'Frame number discontinuity')
    require(max(r['tick'] for r in play)>1 and max(r['inputs'] for r in play)>0, 'No physics or input')
    require(any(len({r[label] for r in play})>1 for label in ('x','y','z')), 'No movement')
    on=[r for r in play if r['applied']]
    if route!=1:
        require(on and f"LNR evaluated {spec['sha256']} {int(on[0]['frame'])}" in text,'No evaluated model')
    else:
        require(not on, 'Expected disabled path')
    after=play[120:]
    elapsed=sum(r['ms'] for r in after)/1000
    times=[r['ms'] for r in after]
    unique=len({r['tick'] for r in after if r['tick']>0})
    spikes=[t>16.667 for t in times]
    info=dict(present=len(frames),play=len(play),enabled=len(on),first=play[0]['ms'],
              transitions=sum(a['on']!=b['on'] for a,b in zip(play,play[1:])),
              warmup=summary([r['ms'] for r in play[:120]]),steady=summary(times),unique=unique,
              seconds=elapsed,simulated_fps=unique/elapsed if elapsed else None,
              over=sum(spikes),clusters=sum(v and not spikes[i-1] if i else v for i,v in enumerate(spikes)),
              driver=next((s for s in text.splitlines() if s.startswith('GL ')),None),
              stages={key:summary([r[key] for r in after if r[key]>=0]) for key in ['cpu','copy','features','compose']},
              vram=None,input_latency=None,desktop_proof=None,
              trace=hashlib.sha256((folder/'frames.csv').read_bytes()).hexdigest())
    if route in (1,2):
        require(unique>=1000 and elapsed>=120,'Short steady run')
    if route==3:
        require('LNR front' not in text and 'Reference failure:' not in text,'Front/target unavailable')
    return info,play


def rgb(folder, fid, tag, w, h):
    p=folder/f'{fid}{tag}.rgba'
    pixels=p.read_bytes()
    require(len(pixels)==w*h*4,'Frame size mismatch')
    return pixels


def channel_codes():
    out=[]
    for i in range(256):
        u=i/255.
        out.append(u/12.92 if u<=.04045 else ((u+.055)/1.055)**2.4)
    return out


def encode(v):
    if not math.isfinite(v) or not 0<=v<=1:
        raise ValueError('CPU output invalid')
    return round(255*(12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055))


def reference(folder, player, env, width, height, x, y):
    values=channel_codes()
    raw=array('f',(values[x[4*(j*width+i)+c]] for j in range(height-1,-1,-1)
                   for i in range(width) for c in range(3)))
    result=subprocess.run([player/'g2cpu.exe','../active/weights.g2',str(width),str(height)],
        input=raw.tobytes(),stdout=subprocess.PIPE,check=True,cwd=folder,env=env,timeout=240)
    data=array('f')
    data.frombytes(result.stdout)
    require(len(data)==width*height*3,'CPU size mismatch')
    return max(abs(encode(data[3*(j*width+i)+c])-y[4*((height-1-j)*width+i)+c])
               for j in range(height) for i in range(width) for c in range(3))


def verify_frames(folder, player, env, play):
    states=[]
    captured=[]
    witness=False
    redraws=0
    for r in play:
        frame,w,h=(int(r[k]) for k in ('frame','w','h'))
        if not (folder/f'{frame}X.rgba').is_file():
            continue
        x,y,z,p=[rgb(folder,frame,key,w,h) for key in 'XYZP']
        require(any(max(x[c::4])>0 for c in range(3)), 'Invalid black input')
        require(all(z[c::4]==p[c::4] for c in range(3)), 'WGL post-swap RGB mismatch')
        active=bool(r['applied'])
        if not states or states[-1]!=active:
            states.append(active)
        if not active:
            require(x==y, 'Disabled path changed pixels')
        changed=sum(x[i:i+3]!=y[i:i+3] and y[i:i+3]==z[i:i+3] for i in range(0,len(x),4))
        row=dict(id=frame, tick=int(r['tick']), applied=active, visible=changed,
                 hashes={tag:hashlib.sha256(a).hexdigest() for tag,a in zip('XYZP',(x,y,z,p))})
        if (folder/f'{frame}D.rgba').is_file():
            require(x==rgb(folder,frame,'D',w,h)==rgb(folder,frame,'B',w,h),'Redraw mismatch')
            require(rgb(folder,frame,'T',2*w,2*h)==rgb(folder,frame,'U',2*w,2*h),'Reference repeat mismatch')
            redraws+=1
        if active and changed>=64 and not witness:
            row['cpu_max_code']=reference(folder, player, env, w,h,x,y)
            require(row['cpu_max_code']<=1,'Independent CPU mismatch')
            witness=True
        captured.append(row)
    require(states[:4]==[False,True,False,True] and witness and redraws,'Insufficient toggle/target evidence')
    return dict(method='WGL GL_FRONT after SDL_GL_SwapWindow',frames=captured,
                desktop_compositor=None, monitor=None, reference_repeats=redraws)
