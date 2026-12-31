"""Open S32 development diagnostics. Synthetic X=T preservation, never blind data."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path

if __name__=="__main__":
    for k in ("MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[k] = "1"

import numpy as np

import phase2
import profile2
from game.proof import codes,floats


ROOT = Path(profile2.__file__).resolve().parent
ORIGINAL = "e968499c9ebba05a0369bda249920172aec5b7b23c62c700eec1131950ccc33b"
FAMILIES = ("wire","fence","hair","reticle","cable","leaf","type","slanted")
L = profile2.L
DELTA = np.array([0.,0.,.25,.5,.75,1.,2.,3.,4.,3.,2.,1.,0.,0.,0.])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stats(x):
    values = np.abs(np.asarray(x,dtype=float))
    if not values.size:
        return dict(n=0,mean=None,p95=None,p99=None,peak=None)
    if not np.isfinite(values).all():
        raise ValueError("Nonfinite measurement")
    return dict(n=int(values.size),mean=float(values.mean()),p95=float(np.percentile(values,95)),
                p99=float(np.percentile(values,99)),peak=float(values.max()))


def signed(x,length):
    result = dict(n=int(x.size),length=float(length))
    for name,sign in (("positive",1.),("negative",-1.)):
        a = np.maximum(sign*x,0.)
        n = int((a>.001).sum())
        result[name] = dict(count=n,area=n/x.size,peak=float(a.max())*sign,
                            width=n/length,energy=float(np.sum(a*a)))
    return result


def load(model):
    import torch
    import spatial
    torch.set_num_threads(1)
    data = Path(model).read_bytes()
    net = spatial.decode(data)
    if net.w not in (8,32):
        raise ValueError("Expected a registered LNG2-2 width")

    @torch.no_grad()
    def infer(x):
        x = np.ascontiguousarray(x,dtype="f")
        if not np.isfinite(x).all() or x.max()>1 or x.min()<0:
            raise ValueError("Invalid input")
        delta = net.layers(spatial.tensor(x))[-1].permute(0,2,3,1).contiguous().numpy()
        if not np.isfinite(delta).all():
            raise ValueError("Non-finite residual")
        return delta,x+delta

    return infer,sha(data),net.w


def post(fn,x):
    return fn(x)[1].clip(0,1)


def photometry(x,pre):
    y = pre.clip(0,1)
    e = y-x
    luma = e@L
    target = x@L
    result = dict(pixels=int(target.size),rgb=stats(e),luma=stats(luma),
                  chroma=stats(e-luma[...,None]),channel_bias=e.reshape(-1,3).mean(0).tolist(),
                  channel_mae=np.abs(e.reshape(-1,3)).mean(0).tolist(),black_shift=None,
                  black_n=int((target<.05).sum()),screen_code=stats(codes(y).astype("i2")-codes(x)),
                  upper=stats((pre-1.).clip(min=0)),lower=stats((-pre).clip(min=0)),
                  white=int(((y==1).all(-1)&(x<1).all(-1)).sum()),
                  black=int(((y==0).all(-1)&(x>0).all(-1)).sum()),
                  clipped=int((((y==0)|(y==1))&(x>0)&(x<1)).sum()))
    if result["black_n"]:
        result["black_shift"] = float(luma[target<.05].mean())
    return result


def gray(fn):
    x = np.full((1,48,48,3),.1,"f")
    x[:,:,24:] = .8
    delta,pre = fn(x)
    result = photometry(x,pre)
    y = pre.clip(0,1)
    for i in (16,22,23,24,25,32):
        result["x"+str(i)] = {k:v[0,24,i].tolist() for k,v in
                              dict(input=x,residual=delta,pre=pre,post=y,code=codes(y)).items()}
    result["pre_error"] = stats(delta)
    result["pre_spread"] = stats(np.ptp(pre,axis=-1))
    result["plateau_channel_range"] = float(np.ptp(y[0,24,32]))
    return result


def crossing(q,level):
    q = np.where(abs(q-level)<=1.e-6,level,q)
    hit = q>=level
    rising = hit.copy()
    rising[...,0] = False
    rising[...,1:] &= ~hit[...,:-1]
    i = rising.argmax(-1)
    a = np.take_along_axis(q,(i-1)[...,None],axis=-1)[...,0]
    b = np.take_along_axis(q,i[...,None],axis=-1)[...,0]
    ok = (i>0)&(a<level)&(b>=level)
    return np.where(ok,i-np.divide(b-level,b-a,out=np.zeros_like(b),where=ok),np.nan)


def step(t,y):
    result = {}
    for v,k in ((t,"target"),(y,"candidate")):
        lo,mid,hi = [crossing(v,level) for level in (.1,.5,.9)]
        result[k] = dict(position=mid,transition=hi-lo,edge10=lo,edge90=hi)
    out = {}
    for k,a in result["target"].items():
        b = result["candidate"][k]
        left,right = np.isfinite(a),np.isfinite(b)
        ok = left&right
        out[k] = stats(a[ok]-b[ok])
        out[k].update(target=int(left.sum()),missing=int((left&~right).sum()),
                      extra=int((right&~left).sum()))
    out["lost"] = out["position"]["missing"]
    return out


def project(img,a,b):
    vector = np.asarray(b)-a
    length2 = float(vector@vector)
    if length2<1.e-8:
        return np.zeros(img.shape[:-1])
    return ((img-a)@vector)/length2


def step_cases(fn):
    names,x,d = phase2._cases(36)
    delta,pre = fn(x)
    output = {}
    sx = floats(codes(x))
    sy = floats(codes(post(fn,sx)))
    for key,image,dist,before,residual,source,dest in zip(names,x,d,pre,delta,sx,sy):
        color,direction,sign = key.split(":")
        a,b = map(np.asarray,phase2.COLORS[color])
        y = before.clip(0,1)
        p = y[dist<-6].mean(0,dtype=float)
        q = y[dist>6].mean(0,dtype=float)
        band = abs(dist)<=6
        length = band.sum()/12
        error = y-np.where((dist>0)[...,None],q,p)
        leaked = project(error,np.zeros(3),b-a)*np.where(dist>0,-1,1)
        channel = np.maximum(before-np.maximum(a,b),0)+np.minimum(before-np.minimum(a,b),0)
        def scan(v):
            if direction=="y":
                v = v.T
            if sign=="-1":
                v = v[:,::-1]
            return v[5:-5]
        def measure(v,low,high,t=image):
            target = scan(project(t,a,b))
            answer = step(target,scan(project(v,low,high)))
            if direction=="diag":
                for field in ("position","transition","edge10","edge90"):
                    for k in ("mean","p95","p99","peak"):
                        if answer[field][k] is not None:
                            answer[field][k] /= 2**.5
            return answer
        row = dict(photometry=photometry(image,before),residual=stats(residual),
                   a_shift=(p-a).tolist(),b_shift=(q-b).tolist(),near_n=int(band.sum()),
                   halo=signed((error@L)[band],length),opposite_color=signed(leaked[band],length),
                   overshoot_channels=[signed(z[band],length) for z in np.moveaxis(channel,-1,0)],
                   calibrated=measure(y,p,q),direct=measure(y,a,b),
                   screen=measure(dest,a,b,source))
        output[key] = row
    return output


def alignment(fn):
    tests = {}
    for h,w in ((48,48),(39,65),(53,71)):
        j,i = np.indices((h,w))
        gray = np.where(i>=w//2+(j%7)-3,.8,.1)+(j%4)*.02
        x = np.repeat(gray[None,...,None],3,-1).astype("f")
        y = post(fn,x)
        test = []
        for u,v in [(a,b) for a in range(4) for b in range(4)]+[(4,0),(0,4),(4,4)]:
            shifted = np.pad(x,((0,0),(v,4-v),(u,4-u),(0,0)),mode="edge")
            err = post(fn,shifted)[:,v:v+h,u:u+w]-y
            inside = (j>=3)&(i>=3)&(j<h-3)&(i<w-3)
            test.append(dict(dx=u,dy=v,inner=stats(err[:,inside]),border=stats(err[:,~inside])))
        tiled = np.empty_like(y)
        for top in range(0,h,17):
            for left in range(0,w,21):
                a,b = max(0,top-2),max(0,left-2)
                tile = post(fn,x[:,a:top+19,b:left+23])
                tiled[:,top:top+17,left:left+21] = tile[:,top-a:top-a+17,left-b:left-b+21]
        seam = (i%21<=1)|(j%17<=1)|(i%21==20)|(j%17==16)
        tests[f"{w}x{h}"] = dict(shifts=test,tile=stats(y-tiled),seam=stats((y-tiled)[:,seam]))
    return dict(results=tests,max_inner=max(r["inner"]["peak"] for t in tests.values() for r in t["shifts"]),
                max_tile=max(t["tile"]["peak"] for t in tests.values()))


def detect(row):
    r = np.where(abs(row-.5)<1.e-6,.5,row)
    high = r>=.5
    i = np.flatnonzero(high[1:]!=high[:-1])
    x = i+(.5-r[i])/(r[i+1]-r[i])
    return x,high[i+1]


def edges(q,y):
    positions,widths = [],[]
    result = dict(lost=0,extra=0,doubled=0,vanished=0,edge_n=0,lines=0)
    for ref,got in zip(q.reshape(-1,q.shape[-1]),y.reshape(-1,y.shape[-1])):
        a,sign = detect(ref)
        b,out = detect(got)
        result["edge_n"] += len(a)
        match,used = {},set()
        for dist,i,j in sorted((abs(x-z),i,j) for i,x in enumerate(a) for j,z in enumerate(b)
                               if sign[i]==out[j] and abs(x-z)<=2):
            if i not in match and j not in used:
                match[i] = j
                used.add(j)
                positions.append(dist)
        result["lost"] += len(a)-len(match)
        result["extra"] += len(b)-len(used)
        for i in range(len(a)-1):
            if not sign[i]:
                continue
            result["lines"] += 1
            if i in match and i+1 in match:
                j,k = match[i],match[i+1]
                if j+1==k:
                    widths.append((b[k]-b[j])-(a[i+1]-a[i]))
                elif j<k:
                    result["doubled"] += 1
            elif not (got[int(np.ceil(a[i])):int(np.floor(a[i+1]))+1]>=.5-1.e-6).any():
                result["vanished"] += 1
    result.update(position=stats(positions),width=stats(widths))
    return result


def glyph(u,v):
    # Original five-row bitmap digits, used only for the measuring chart.
    letters = ("111101101101111","010110010010111","111001111100111")
    i = np.floor(u+6).astype(int)
    j = np.floor(v+2.5).astype(int)
    table = np.zeros((5,12),bool)
    for k,letter in enumerate(letters):
        table[:,4*k:4*k+3] = (np.array(list(letter)).reshape(5,3)=="1")
    return (i>=0)&(i<12)&(j>=0)&(j<5)&table[j%5,i%12]


def sample(name,u,v):
    if name=="wire":
        return abs(u-2*np.cos(v*.22))<=.48
    if name=="fence":
        return (abs(u)<14)&(np.minimum(abs((u+.51*v)%7-3.5),abs((u-.51*v)%7-3.5))<=.6)
    if name=="hair":
        return np.minimum.reduce([abs(u-k*3-(k+.5)*np.sin(v*.19+k)) for k in (-2,-1,0,1,2)])<=.42
    if name=="reticle":
        return (abs(np.hypot(u,v)-7)<.53)|((np.maximum(abs(u),abs(v))<10)&(np.minimum(abs(u),abs(v))<.51))
    if name=="cable":
        return np.minimum(abs(u-.04*v*v+3),abs(u+.04*v*v-4))<.95
    if name=="leaf":
        return (abs(v)<10)&(abs(u-1.7*np.sin(v*.4))<.4+2.7*(1-abs(v)/10))
    if name=="type":
        return glyph(u/1.2,v/1.5)
    if name=="slanted":
        return (abs(v)<11)&(abs(u-v*.76)<.85)
    raise ValueError(name)


def coverage(name,scale):
    j,i = np.indices((28,52),dtype="f")
    u,v = i-23-DELTA[:,None,None], j-13.5
    m = sum(sample(name,(u+a)/scale,(v+b)/scale).astype("f")
            for a in (-.375,-.125,.125,.375) for b in (-.375,-.125,.125,.375))
    return m/16


def stabilize(values):
    x = np.arange(5,46)[None,:]+DELTA[:,None]
    left = x.astype(int)
    frame = np.arange(len(x))[:,None]
    fraction = (x-left)[:,None,:]
    return ((1-fraction)*values[frame,:,left].swapaxes(1,2)+
            fraction*values[frame,:,left+1].swapaxes(1,2))


def family(fn,name):
    results,all_q,all_r,all_flicker = {},[],[],[]
    for tag,scale in (("near",1.35),("far",.75)):
        q = coverage(name,scale)
        a,b = np.array([.035,.029,.016],"f"),np.array([.84,.78,.69],"f")
        if name in ("fence","hair","cable","type"):
            a,b = b,a
        if name=="leaf":
            a,b = np.array([.53,.72,.85],"f"),np.array([.014,.19,.055],"f")
        x = (a+q[...,None]*(b-a)).astype("f")
        _,pre = fn(x)
        y = pre.clip(0,1)
        z = project(y,a,b)
        # Same sampled target and candidate geometry, including at half coverage.
        label = project(x,a,b)
        aligned = stabilize((y-x)@L)
        flicker = np.diff(aligned,axis=0)
        out = edges(label,z)
        flat = np.stack((np.broadcast_to(a,x.shape[1:]),np.broadcast_to(b,x.shape[1:])))
        low,high = post(fn,flat).mean((1,2),dtype=float)
        light = (high-low)@(b-a)
        sx = floats(codes(x))
        sy = floats(codes(post(fn,sx)))
        out.update(photometry=photometry(x,pre),flicker=stats(flicker),
                   screen=edges(project(sx,a,b),project(sy,a,b)),
                   calibrated=edges(label,project(y,low,high)) if light>0 else None,
                   anchor=stats(aligned[-1]-aligned[0]),sha256=sha(x.tobytes()))
        results[tag] = out
        all_q.append(label)
        all_r.append(z)
        all_flicker.append(flicker)
    result = edges(np.concatenate(all_q),np.concatenate(all_r))
    result.update(scales=results,flicker=stats(all_flicker))
    return result


def colors(fn):
    u = np.arange(36,dtype="f")[None,:]
    v = np.arange(20,dtype="f")[:,None]
    tone = np.array([.0,.001,.005,.01,.02,.04,.08,.12,.2,.35,.5,.7,.8,.9,.95,.99,1.],"f")
    bank = {
        "black":np.zeros((1,20,36,3),"f"),
        "neutral":np.broadcast_to(tone[:,None,None,None],(len(tone),20,36,3)),
        "shadow_detail":np.repeat((.026+.012*np.cos(u*1.5)*np.sin(v*.9))[None,...,None],3,-1),
        "dark_to_light":np.broadcast_to((u/35)**2,(20,36))[None,...,None]*np.ones(3),
        "skin_like":np.array([[.78,.43,.29],[.3,.122,.070],[.13,.051,.029]])[:,None,None,:]*np.ones((1,20,36,1)),
        "saturated":np.array([[.99,.01,.05],[.015,.01,.98],[.001,.94,.033],[.93,.84,.001]])[:,None,None,:]*np.ones((1,20,36,1)),
        "backlight":np.where((np.abs(u-18-v*.1)<1)[None,...,None],[.008,.007,.006],[.97,.96,.91]),
    }
    results = {}
    for k,img in bank.items():
        x = np.ascontiguousarray(img,dtype="f")
        _,pre = fn(x)
        y = pre.clip(0,1)
        row = photometry(x,pre)
        row["per_frame_bias"] = (y-x).mean((1,2),dtype=float).tolist()
        row["temporal_error"] = stats(np.diff((y-x)@L,axis=0)) if k=="neutral" else None
        row["tone_range"] = stats(np.ptp(y,-1)) if k in ("black","neutral") else None
        row["gradient_error"] = stats(np.diff((y-x)@L,axis=2))
        row["detail_target"] = stats(np.diff(x@L,axis=2))
        row["detail_output"] = stats(np.diff(y@L,axis=2))
        results[k] = row
    return results


def hud_trial(fn,x,y):
    j,i = np.indices(x.shape[1:3])
    t = np.arange(len(x))[:,None,None]
    glyphs = glyph(i-10,j-5)
    masks = dict(counter=glyphs,health=(j==2)&(i>23)&(i<40),reticle=sample("reticle",i-24,j-22),
                 weapon=(j>30)&(i>31)&(i<j+4),subtitle=glyph(i-13,j-42),
                 menu=(t%8>=4)&(i>5)&(i<14)&(j>12)&(j<27))
    alpha = np.zeros(x.shape[:-1],"f")
    rgb = np.ones_like(x)*.98
    for k,m in masks.items():
        hit = np.broadcast_to(m,alpha.shape)
        if k=="health":
            rgb[hit] = [.94,.03,.01]
        alpha[hit] = .6 if k in ("menu","weapon","subtitle") else 1.
    a = alpha[...,None]
    source = x*(1-a)+rgb*a
    ideal = y*(1-a)+rgb*a
    late = post(fn,source)
    auto = (source.min(-1)>.93)&(np.ptp(source,axis=-1)<.005)
    restored = np.where(auto[...,None],source,late)
    hud = alpha>0
    near = np.lib.stride_tricks.sliding_window_view(np.pad(hud,((0,0),(1,1),(1,1))),(3,3),axis=(1,2)).any((-1,-2))
    label = (alpha[1:]==alpha[:-1])
    axis = rgb-y
    energy = (axis*axis).sum(-1)
    visible = energy>=.01
    # Estimate coverage after the incorrect late ordering on high-contrast controls.
    estimated = np.divide(((late-y)*axis).sum(-1),energy,where=visible,out=np.zeros_like(alpha))
    complete = visible.all(-1)
    center = (alpha[:,1:,:]>0)|(alpha[:,:-1,:]>0)
    detail = np.diff((late-ideal)@L,axis=1)
    return dict(estimated_alpha=stats((estimated-alpha)[visible]),
                high_contrast_rows=int(complete.sum()),edge=edges(alpha[complete],estimated[complete]),
                hud_detail=stats(detail[center]),
                opaque=stats((late-ideal)[alpha==1]),semi=stats((late-ideal)[alpha==.6]),
                natural_world=stats((ideal-source)[alpha==.6]),outside=stats((late-ideal)[near&~hud]),
                automatic=stats((restored-ideal)[hud]),false_positive=stats(auto[~hud]),
                miss=stats(~auto[hud]),mask_flicker=stats((auto[1:]!=auto[:-1])[label]),
                by_region={k:stats((late-ideal)[np.broadcast_to(m,hud.shape)]) for k,m in masks.items()},
                pre_hud_simulation=stats((ideal-rgb)[alpha==1]),pixels=int(hud.sum()))


def velocity(fn,x):
    rows = {}
    for speed in (1,3):
        path = [0,0]+list(range(speed,13,speed))+list(range(12-speed,-1,-speed))+[0,0]
        frames = np.stack([np.roll(x,k,axis=1) for k in path])
        out = post(fn,frames)
        aligned = np.stack([np.roll(a,-k,axis=1)[4:-4,4:30] for k,a in zip(path,out)])
        corr = aligned-x[4:-4,4:30]
        rows[str(speed)] = dict(path=path,frame_ms=1000/60,aligned=stats(aligned-aligned[:1]),
                                world_flicker=stats(np.diff(corr@L,axis=0)),
                                magnitude=np.abs(corr).mean((1,2,3),dtype=float).tolist(),
                                energy=(corr**2).mean((1,2,3),dtype=float).tolist(),
                                end=stats(aligned[-1]-aligned[0]))
    return rows


def events(fn):
    j,i = np.indices((48,48),dtype="f")
    base = .12+.12*np.cos(.43*i)*np.sin(.31*j)
    x = (.01+base[...,None]*np.array([.89,.75,.41])).astype("f")
    x[10:26,22:24] = [.95,.65,.44]
    x[5:11,15:27] = .97
    z = np.roll(x,1,axis=1)
    y = np.roll(x,3,axis=1)
    particles = np.where(((i*17+j*19)%43==1)[...,None],[.83,.61,.39],x)
    cover = np.where(((i>18)&(i<36))[...,None],[.81,.02,.044],x)
    reflection = np.exp(-((j-15)**2+(i-27)**2)/12)[...,None]
    burst = np.maximum(0,1-np.hypot(i-25,j-20)/15)[...,None]*np.array([1,.64,.32])
    phases = dict(start=x,still=x,slow=z,subpixel=.5*(x+z),fast=y,
                  turn=np.rot90(x),reverse=z,stop=x,occluder=cover,reveal=x,dark=x*.12,
                  flash=x+.8,injury=x*[1,.2,.22],explosion=x+burst,blur=(x+z+y)/3.,
                  sparks=particles,reflection=x+reflection,cut=1.-x,
                  return0=x,return1=x,return2=x,return3=x)
    seq = np.asarray(list(phases.values()),dtype="f").clip(0,1)
    out = post(fn,seq)
    backward = post(fn,seq[::-1].copy())[::-1]
    resized = post(fn,seq[:1,:35,:39])
    restart = post(fn,seq[:1])
    skip = post(fn,seq[::2])
    if resized.shape!=(1,35,39,3):
        raise ValueError("Resized output shape")
    other = seq.copy()
    other[12:] = .1
    changed_future = stats(post(fn,other)[:12]-out[:12])
    other[:12],other[12:] = .1,seq[12:]
    changed_past = stats(post(fn,other)[12:]-out[12:])
    near = (slice(4,-4),slice(4,-4))
    shifts = {}
    for name,delta in (("slow",1),("fast",3),("reverse",1),("stop",0),("reveal",0)):
        k = list(phases).index(name)
        aligned = np.roll(out[k],-delta,axis=1)[near]
        correction = aligned-x[near]
        shifts[name] = dict(delta=stats(aligned-out[0][near]),amount=stats(correction),
                            energy=float((correction**2).mean()))
    decay = np.abs(out[-4:]-out[0]).max((1,2,3))
    above = np.flatnonzero(decay>.001)
    censored = bool(decay[-1]>.001)
    n = None if censored else int(above[-1])+1 if above.size else 0
    return dict(sha256=sha(seq.tobytes()),reverse_max=stats(backward-out)["peak"],
                skip=stats(skip-out[::2]),restart=stats(restart-out[:1]),
                resized=stats(resized[:,3:-3,3:-3]-out[:1,3:32,3:36]),
                same_pose=shifts,changed_future=changed_future,changed_past=changed_past,
                velocities=velocity(fn,x),frames_to_return=n,ms_at_60hz=None if censored else 1000*n/60,
                censored=censored,decay=decay.tolist(),hud=hud_trial(fn,seq,out),
                error={k:stats(o-v) for k,o,v in zip(phases,out,seq)},
                temporal_error=stats(np.diff((out-seq)@L,axis=0)))


def profiles(fn):
    raw,screen = {},{}
    for name,case in profile2.CASES.items():
        x = profile2.images(case)
        for direction in ("x","y"):
            def axis(a):
                return a if direction=="x" else a.swapaxes(1,2)
            y = axis(post(fn,axis(x)))
            key = name+"_"+direction
            raw[key] = profile2.measure(x,y,case)
            sx = floats(codes(x))
            encoded = profile2.measure(sx,floats(codes(axis(post(fn,axis(sx))))),case)
            screen[key] = encoded
    totals = profile2.aggregate(list(raw.values()))
    if totals["rows"]!=10080:
        raise ValueError("P1 scope truncated")
    return dict(totals=totals,screen_totals=profile2.aggregate(list(screen.values())),
                by_case=raw,screen_cases=screen)


def summary(families):
    out = {}
    for key in ("position","width","flicker","lost","extra","vanished","doubled"):
        pairs = {}
        count = 0
        for name,d in families.items():
            if key in ("position","width","flicker"):
                value,n = d[key]["mean"],d[key]["n"]
            else:
                n = d["lines"] if key in ("vanished","doubled") else d["edge_n"]
                value = d[key]/n if n else None
            if value is not None:
                pairs[name] = value
            count += n
        row = dict(n=len(pairs),coverage=len(pairs)/len(families),samples=count,
                   mean=None,ci=None,p95=None,worst=None)
        if pairs:
            x = np.array(list(pairs.values()))
            samples = np.random.default_rng(2027).choice(x,(4000,len(x))).mean(1)
            row.update(mean=float(x.mean()),p95=float(np.percentile(x,95)),
                       ci=np.percentile(samples,[2.5,97.5]).tolist(),worst=max(pairs,key=pairs.get))
        out[key] = row
    return out


def run(model):
    fn,identity,width = load(model)
    legacy = profiles(fn)
    baseline = phase2.sweep(lambda x:post(fn,x))
    old = legacy["totals"]
    if identity==ORIGINAL:
        for key,expected in (("position",.51575),("width",.66755),("transition",1.33385),
                             ("transition_missing",192)):
            if abs(old[key]-expected)>.00005:
                raise ValueError("P1 baseline differs: "+key)
        if abs(baseline["bright_peak"]-.105489)>.00005 or abs(baseline["dark_peak"]-.030212)>.00005:
            raise ValueError("Different G2 halo baseline")
    families = {name:family(fn,name) for name in FAMILIES}
    return dict(scope="development_only_X_equals_T",synthetic=True,blind=False,
                model=identity,width=width,script=sha(Path(__file__).read_bytes()),
                dependencies={p.name:sha(p.read_bytes()) for p in
                              (ROOT/"profile2.py",ROOT/"phase2.py",ROOT/"spatial.py",ROOT/"game/proof.py")},
                gray=gray(fn),steps=step_cases(fn),phase=baseline,p1=legacy,
                alignment=alignment(fn),color=colors(fn),events=events(fn),
                families=families,summary=summary(families))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model",type=Path,default=ROOT/"models/s32.g2")
    parser.add_argument("--out",required=True,type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a new output file")
    evidence = run(args.model)
    payload = json.dumps(evidence,allow_nan=False,separators=(",",":")).encode()
    with args.out.open("xb") as file:
        file.write(gzip.compress(payload,mtime=0) if args.out.suffix==".gz" else payload)
    print(json.dumps({k:evidence[k] for k in ("model","width","summary")},indent=2))
