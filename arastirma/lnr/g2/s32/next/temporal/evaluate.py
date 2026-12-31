"""Controlled current-frame color leakage versus true history leakage."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys

if __name__=="__main__":
    for library in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
        os.environ[library]="1"

import numpy as np
import torch
import measure2 as m
import radiance
from game.proof import codes,floats
from silver import look

HERE=Path(__file__).resolve().parent
TIME=np.array([0,0,1,2,5,8,8,6,4,3,2,1,0,0,-1,-3,-2,0,0,0])
FAMILIES=("slats","arch","weave","tile","ring","dark","reed","neutral")
MODES=("fp32","srgb8")
CLOCK=60
AGES=("1","2","3_6","7p")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def transfer(x,mode):
    if mode=="fp32":
        return x
    if mode=="srgb8":
        return floats(codes(x))
    raise ValueError("unknown precision")


def labels(uv,mv,obj,x0,x,old):
    """Project the current background onto the actual previous screen, never future frames."""
    f,h,w=obj.shape
    j,i=np.indices((h,w),dtype=int)
    u,v=i[None]+mv[...,0],j[None]+mv[...,1]
    valid=(u>=0)&(u<w)&(v>=0)&(v<h)
    valid[0]=False
    k=(np.maximum(0,np.arange(f)-1))[:,None,None]
    prev=(k,np.rint(v).astype(int).clip(0,h-1),np.rint(u).astype(int).clip(0,w-1))
    reveal=~obj&obj[prev]&valid
    old[reveal]=x[prev][reveal]
    return dict(x=x,x0=x0,t=x.copy(),t0=x0.copy(),old=old,uv=uv,mv=mv,valid=valid,
                id=np.where(obj,7,1).astype("u1"),depth=np.where(obj,.25,.8).astype("f"),
                occluded=reveal,cut=np.arange(f)==0,mixed=np.zeros_like(obj),hud=np.zeros_like(obj),
                changed=np.zeros_like(obj),material=(~obj).astype("u1"))


def episode(family,mode="fp32",reverse=False):
    name=FAMILIES[family]
    j,i=np.indices((17,81),dtype="f")
    offset=TIME[:,None,None]
    u=i-offset
    v=np.broadcast_to(j,u.shape)
    angle=(v-8)*.25
    bounds=(np.zeros_like(v),2*np.cos(angle),((v//3)%2)*3,(v-8)*.42,
            3*np.sin(angle*2),-np.abs(v-8)*.46,np.sin(v*1.6)*2,(v-8)*-.35)
    sign=(1 if family%2==0 else -1)
    dist=np.maximum(0,np.arange(len(TIME))-8)[:,None,None]*(2+family%3)
    center=40+sign*dist+bounds[family]
    half_width=5+(family%3)+((j%3)==1)
    obj=abs(u-center)<=half_width
    if name=="slats":
        q=(u%9<4).astype("f")
    elif name=="arch":
        q=np.cos(np.hypot(u-38,v-13)*.41)
    elif name=="weave":
        q=np.sin(u*1.3)*np.cos(v*1.7)
    elif name=="tile":
        q=((u//7+v//4)%2)*2-1.
    elif name=="ring":
        q=np.cos(np.hypot(u-45,v-8)*1.2)
    elif name=="dark":
        q=np.cos((u+v)*.2)*np.sin(u*.72)
    elif name=="reed":
        q=np.cos(u*.41+v*.3)
    else:
        q=np.where((u>32)&(u<62),1.,0.)
    rgb=np.stack([.33+.22*q,.29+.17*np.cos(u*.43+v*.07),.35+.25*np.sin(v*.41+q)],-1)
    if name=="dark":
        rgb*=.070
    if name=="neutral":
        rgb=np.repeat((.04+.72*q)[...,None],3,axis=-1)
    x0=transfer(rgb.astype("f"),mode)
    color=np.asarray(([.93,.04,.13],[.04,.9,.88],[.07,.14,.82],[.92,.75,.045],
                      [.7,.02,.65],[.98,.65,.52],[.83,.05,.12],[.04,.04,.04])[family],"f")
    fill=1-color if reverse else color
    x=transfer(np.where(obj[...,None],fill,rgb).astype("f"),mode)
    uv=np.stack((u,v),-1).astype("f")
    mv=np.zeros_like(uv)
    mv[1:,...,0]=-np.diff(TIME)[:,None,None]
    # Foreground is a translating screen-space card. It has its own surface coordinates.
    uv[...,0][obj]=(u-sign*dist)[obj]
    mv[1:,...,0]-=sign*np.diff(dist,axis=0)*obj[1:]
    return labels(uv,mv,obj,x0,x,np.zeros_like(x))


def maxerr(x):
    return float(np.max(abs(x),initial=0))


def cause(q,fn,inv=None,pair=None):
    x=q["x"]
    if inv is None:
        inv=np.where((q["id"]==7)[...,None],1-x,x)
    history=9
    a,b=pair if pair is not None else (fn(x),fn(inv))
    # Output must match the appropriate uninterrupted stream on each side.
    switch=np.concatenate((inv[:history],x[history:]))
    c=fn(switch)
    changed=c[history]-b[history]
    reveal=q["occluded"][history]
    if not reveal.any() or maxerr((switch[history]-inv[history])[reveal])>0:
        raise ValueError("same newly exposed RGB required")
    return dict(past=maxerr(c[history:]-a[history:]),future=maxerr(c[:history]-b[:history]),
                current_on_reveal=maxerr(changed[reveal]),current_rgb_difference=maxerr(switch[history]-inv[history]),
                current_n=int(reveal.sum()),single=maxerr(fn(x[history:history+1])-a[history:history+1]))


def spans(age):
    return zip(AGES,(age==1,age==2,(age>=3)&(age<=6),age>=7))


def measure(q,y,y0):
    links=m._timeline(q)
    age,old=m._carry(q,links,True)
    row={}
    m._traces(row,q,y,y0,age,old)
    m._temporal(row,q,y-q["t"],links,age)
    # A conservative per-pixel end-of-sequence rule, independent of age means.
    v=old-q["t0"]
    norm=np.linalg.norm(v,axis=-1)
    valid=((age>0)&~q["changed"]&(norm>=.02)&(np.max(abs(q["t"]-q["t0"]),axis=-1)<=1e-5))
    projection=np.sum((y-y0)*v,-1)/norm.clip(min=.02)
    # An observed trail that leaves the image or loses correspondence is censored too.
    continuing=np.zeros_like(valid)
    for frame in range(1,len(valid)):
        active=valid[frame]&(age[frame]>1)
        continuing[frame-1,links[3][frame][active],links[2][frame][active]]=True
    for name,sign in (("ghost",1),("reverse",-1),("any",0)):
        amount=abs(projection) if sign==0 else sign*projection
        hit=valid&(amount>.001)
        last=int(age[hit].max(initial=0)) if valid.any() else None
        end=bool(hit[-1].any()) if valid.any() else None
        row[name+"_last_visible"]=last
        row[name+"_present_at_end"]=end
        unresolved=bool((hit&~continuing).any()) if valid.any() else None
        row[name+"_unresolved"]=unresolved
        row[name+"_fade_ms"]=None if unresolved or last is None else 1000*last/CLOCK
    for suffix,zone in spans(age):
        keep=valid&zone
        if int(keep.sum())!=row["ghost"+suffix+"_n"]:
            raise ValueError("denominator disagreement")
        row["rgb_delta"+suffix]=m._mean(np.abs((y-y0)[keep]))
        row["peak"+suffix]=maxerr(projection[keep]) if keep.any() else None
    mask=(q["id"]!=7)&(age==0)&~q["hud"]
    row["near_control"]=m._mean(np.abs((y-y0)[mask]))
    row["near_control_n"]=int(mask.sum())
    # A sufficient condition for equal local windows is absence of any object
    # in the horizontal band, on every row in the picture.
    columns=(q["id"]==7).any(axis=1)
    for pad in (2,18,31):
        padded=np.pad(columns,((0,0),(pad,pad)))
        present=np.lib.stride_tricks.sliding_window_view(padded,2*pad+1,axis=1).any(-1)
        equal=~present[:,None,:]&(q["id"]!=7)
        row["same_band"+str(pad)]=maxerr((y-y0)[equal]) if equal.any() else None
        row["same_band"+str(pad)+"_n"]=int(equal.sum())
    row["reveal_rgb_diff"]=maxerr((q["x"]-q["x0"])[valid])
    return row


def jump_case(shift=0.):
    f,h,w=19,8,16
    k,j,i=np.indices((f,h,w),dtype="f")
    uv=np.stack((i-shift*k,j),axis=-1)
    mv=np.zeros_like(uv)
    mv[1:,...,0]=-shift
    x0=np.full((f,h,w,3),.2,"f")
    x=x0.copy()
    x[:9]=[.8,.2,.2]
    return labels(uv,mv,k<9,x0,x,np.zeros_like(x))


def controls():
    q=jump_case()
    y=q["t"].copy()
    y[11]+=.07
    a=measure(q,y,q["t0"])
    y[2]+=.11
    b=measure(q,y,q["t0"])
    q["t"][11]+=.07
    c=measure(q,y,q["t0"])
    q=jump_case(.5)
    q["mixed"][10,:,5]=True
    y=q["t"].copy()
    y[10]+=np.arange(16,dtype="f")[None,:,None]*.01
    y[11]+=(np.arange(16,dtype="f")[None,:,None]-.5)*.01
    y[10,:,5]+=.1
    d=measure(q,y,q["t0"])
    q=jump_case()
    y=q["t"].copy()
    y[9,...,0]+=.03
    y[10,...,0]-=.02
    y[-1,...,0]+=.11
    e=measure(q,y,q["t0"])
    q["changed"][9]=True
    q["t"][9]+=.015
    h=measure(q,y,q["t0"])
    return dict(jump=a["surface_jump23"],n=a["surface_jump23_n"],legacy=a["sequence_jump23"],
                unrelated=b["sequence_jump23"],still_jump=b["surface_jump23"],legitimate=c["surface_jump23"],
                fractional=d["surface_jump23"],excluded_taps=d["jump_mixed_age_n"],fractional_n=d["surface_jump23_n"],
                ghost1=e["ghost1"],reverse2=e["reverse2"],censored=e["any_present_at_end"],fade_ms=e["any_fade_ms"],
                lighting_excluded=h["ghost1"])


def same_surface(fn,mode):
    """Analytic camera translation, stop and reversal. All interior inputs match."""
    j,i=np.indices((17,106))
    k=i[None]-TIME[:,None,None]
    x=np.stack((.22+.12*np.sin(k*.68),.3+.24*np.cos(k*.18+j*.6),.34+.2*np.sin(k*.6-j*.27)),axis=-1)
    x=transfer(x.astype("f"),mode)
    y=fn(x)
    speed=np.diff(TIME,prepend=TIME[0])
    def track(values):
        return np.stack([a[:,35+dx:65+dx] for a,dx in zip(values,TIME)])
    source,aligned=track(x),track(y)
    if not np.array_equal(source,np.broadcast_to(source[0],source.shape)):
        raise ValueError("different content")
    delta=aligned-source
    amp=np.abs(delta).mean((1,2,3),dtype=float)
    energy=np.square(delta).mean((1,2,3),dtype=float)
    groups={}
    for name,mask in (("static",speed==0),("slow",abs(speed)==1),("fast",abs(speed)>1),
                      ("reverse",speed<0),("positive",speed>0)):
        groups[name]=dict(frames=int(mask.sum()),magnitude=float(amp[mask].mean()),
                          energy=float(energy[mask].mean()),max_diff=maxerr(aligned[mask]-aligned[0]))
    return dict(offset=TIME.tolist(),magnitude=amp.tolist(),energy=energy.tolist(),groups=groups,
                peak=maxerr(aligned-aligned[0]),initial_active=bool(amp[0]>1e-6),
                flicker=m._mean(np.abs(m._luma(np.diff(delta,axis=0)))))


def stats(values):
    a=np.array(values,dtype=float)
    if not a.size or not np.isfinite(a).all():
        raise ValueError("incomplete paired sample")
    draws=np.random.default_rng(2027).choice(a,(4000,len(a))).mean(1)
    return dict(mean=float(a.mean()),min=float(a.min()),max=float(a.max()),worst=int(a.argmax()),
                ci=np.percentile(draws,[2.5,97.5]).tolist(),families=len(values))


def trial(fn,mode):
    rows={}
    for family,name in enumerate(FAMILIES):
        direct=episode(family,mode)
        reverse=episode(family,mode,True)
        a=fn(direct["x"])
        b=fn(reverse["x"])
        y0=fn(direct["x0"])
        if any(t.shape!=a.shape or not np.isfinite(t).all() or t.min()<0 or t.max()>1 for t in (a,b,y0)):
            raise ValueError("temporal response")
        row=dict(normal=measure(direct,a,y0),inverted=measure(reverse,b,y0),
                 attribution=cause(direct,fn,reverse["x"],(a,b)))
        row["input_sha256"]=hashlib.sha256(direct["x"].tobytes()+reverse["x"].tobytes()).hexdigest()
        rows[name]=row
    return rows


def compare(rows):
    curves={}
    support=all(int(row[p]["ghost"+age+"_n"])>=64
                for group in rows.values() for row in group.values() for p in ("normal","inverted") for age in AGES)
    fields=[sign+age+key for sign in ("ghost","reverse") for age in AGES for key in ("","_area","_p95")]
    fields+=[prefix+age for prefix in ("background","rgb_delta") for age in AGES]
    fields+=["surface_jump23","surface_jump23_rgb","surface_jump23_chroma","flicker","near_control"]
    for key in fields:
        seq={label:np.array([[families[name][pole][key] for pole in ("normal","inverted")]
                             for name in FAMILIES],"d") for label,families in rows.items()}
        if not all(np.isfinite(a).all() for a in seq.values()):
            curves[key]=None
            support=False
            continue
        values={k:a.mean(axis=1) for k,a in seq.items()}
        curves[key]=dict(scores={label:stats(v) for label,v in values.items()},
                         paired={label:stats(values["Y"]-v) for label,v in values.items() if label!="Y"},
                         worst_polarity_vs_G32=float((seq["Y"]-seq["G32"]).max()))
    gates=[sign+age+key for sign in ("ghost","reverse") for age in AGES for key in ("","_area")]
    failed=[key for key in gates if curves[key] is None or
            curves[key]["paired"]["G32"]["mean"]>1.e-6 or
            curves[key]["worst_polarity_vs_G32"]>.001]
    current=rows["Y"]
    extremes={key:max(record["attribution"][key] for record in current.values())
              for key in ("past","future","single","current_on_reveal")}
    common=[row[p] for row in current.values() for p in ("normal","inverted")]
    equal=max(t["same_band31"] for t in common)
    causal=max(extremes[k] for k in ("past","future","single"))<=1e-6
    tails=sum(t["any_unresolved"] for t in common)
    return dict(metrics=curves,failed=failed,age_support=support,causal=causal,causal_peaks=extremes,
                same_band31=equal,bounded_context=(equal<=1e-6),unresolved=int(tails),surface_jump_min_n=min(t["surface_jump23_n"] for t in common),
                present_at_end=int(sum(t["any_present_at_end"] for t in common)),
                spatial_only=causal and extremes["current_on_reveal"]>1e-6)


def run(model_path,alpha=None):
    path=Path(model_path)
    before=sha(path)
    if alpha is not None and (not 0<=alpha<=1 or not np.isfinite(alpha)):
        raise ValueError("alpha must be preselected in [0,1]")
    torch.set_num_threads(1)
    look.check_pins()
    identity=controls()
    if not (abs(identity["jump"]-.07)<1.e-6 and identity["n"]==128 and identity["fractional"]<=1e-6
            and identity["excluded_taps"]>0 and identity["censored"] and identity["lighting_excluded"] is None):
        raise ValueError("broken age controls")
    runners=look.inference(path)
    detail={}
    result={}
    for mode in MODES:
        methods=dict(X=lambda x:x,**runners)
        if alpha is not None and 0<alpha<1:
            methods["alpha"]=lambda x:x+alpha*(runners["S32"](x)-x)
        entries={}
        for name,fn in methods.items():
            def generate(x):
                return transfer(fn(x),mode)
            entries[name]=trial(generate,mode)
        if alpha in (0,1):
            # Reuse identical end-point measurements without doubling the number of families.
            ref=entries["S32" if alpha else "X"]
            entries["alpha"]=ref
        summary=compare(entries)
        if alpha in (0,1):
            entries.pop("alpha")
        camera=same_surface(lambda x:transfer(runners["Y"](x),mode),mode)
        summary["camera"]=camera
        summary["pass"]=bool(summary["age_support"] and summary["causal"] and summary["bounded_context"]
                             and not summary["failed"]
                             and summary["unresolved"]==0 and camera["peak"]<=1.e-6)
        result[mode]=summary
        detail[mode]=entries
    if sha(path)!=before:
        raise ValueError("changed model")
    model=radiance.load(path)
    files=[Path(__file__),HERE/"ON-KAYIT.md",Path(radiance.__file__),Path(m.__file__),Path(look.__file__)]
    if model.version!=1:
        import contextnet
        files.append(Path(contextnet.__file__))
    if model.version==14:
        import projection
        files.append(Path(projection.__file__))
    if model.version in (13,14):
        import frame
        import photometry
        files.extend((Path(frame.__file__),Path(photometry.__file__)))
    report=dict(label=path.stem,sha256=before,synthetic=True,split="dev",scope="surface and causality X=T",
                frame_rate_assumption=CLOCK,summary=result,rows=detail,controls=identity,alpha=alpha,
                alpha_is_a_matched_claim=False,pins=look.PINS,
                tools={p.name:sha(p) for p in files})
    report["pass"]=all(q["pass"] for q in result.values())
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--model",type=Path,required=True)
    p.add_argument("--alpha",type=float)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    if args.out.exists():
        p.error("select a new output")
    report=run(args.model,args.alpha)
    payload=json.dumps(report,separators=(",",":"),allow_nan=False).encode()
    with args.out.open("xb") as file:
        file.write(gzip.compress(payload,mtime=0) if args.out.suffix==".gz" else payload)
    print(report["label"],report["sha256"],report["pass"])
    for mode in MODES:
        summary=report["summary"][mode]
        print(mode,summary["causal_peaks"],summary["failed"])
