"""LNG3 open X=T preservation probes. Synthetic regressions only."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys

if __name__=="__main__":
    for name in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS"):
        os.environ[name]="1"

import numpy as np
import torch
import radiance
import phase2
import shape32 as s
from game.proof import codes,floats

HERE=Path(__file__).resolve().parent
SIGNALS=("fp32","srgb8")
PAD=31
LIMITS=dict(bright=.022886395,dark=.001772583)
L=s.L
PATH=np.r_[0.,np.arange(9)/8.,1.5,2.,3.,4.,3.,1.,0.,-.5,-1.,-.5,0.,0.]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def transfer(x,mode):
    if mode=="srgb8":
        return floats(codes(x))
    if mode=="fp32":
        return x
    raise ValueError("transfer")


def response(fn,x,mode):
    x=transfer(np.ascontiguousarray(x,dtype="f"),mode)
    _,pre=fn(x)
    if not np.isfinite(pre).all() or pre.shape!=x.shape:
        raise ValueError("invalid raw response")
    return x,pre,transfer(pre.clip(0,1),mode)


def match(a,sign,b,direction):
    """Maximize cardinality, then minimize total displacement, preserving order."""
    if (len(a)==len(b) and np.array_equal(sign,direction)
            and (not len(a) or abs(a-b).max()<=2)):
        return dict(enumerate(range(len(a))))
    n,m=len(a),len(b)
    if min(n,m)==0:
        return {}
    prior=[(0,0.,())]*(m+1)
    for i,x in enumerate(a):
        row=[(0,0.,())]
        for j,y in enumerate(b):
            best=max(prior[j+1],row[-1])
            diff=abs(x-y)
            if sign[i]==direction[j] and diff<=2:
                k,d,pairs=prior[j]
                best=max(best,(k+1,d-diff,pairs+((i,j),)))
            row.append(best)
        prior=row
    return dict(prior[-1][2])


def transitions(row,cross,up):
    """The outer two threshold crossings must belong to the same half-level edge."""
    if not len(cross):
        return []
    q=row.tolist()
    widths=[]
    for index,(loc,rising) in enumerate(zip(cross,up)):
        # Determine the bracketing sample pair, including an exact .5 plateau.
        j=int(loc)
        if (q[j]>=.5-1e-6)==bool(rising):
            j-=1
        left,right=j,j+1
        low=.1 if rising else .9
        high=.9 if rising else .1
        while left>=0 and (q[left]>low+1e-6 if rising else q[left]<low-1e-6):
            left-=1
        while right<len(q) and (q[right]<high-1e-6 if rising else q[right]>high+1e-6):
            right+=1
        if left<0 or right>=len(q):
            widths.append(None)
            continue
        def interp(k,level):
            a,b=q[k],q[k+1]
            if abs(a-level)<=1e-6:
                return float(k)
            if abs(b-level)<=1e-6:
                return float(k+1)
            return k+(level-a)/(b-a)
        l,h=interp(left,low),interp(right-1,high)
        if (index>0 and l<=cross[index-1]) or (index+1<len(cross) and h>=cross[index+1]):
            widths.append(None)
        else:
            widths.append(h-l)
    return widths


def lines(reference,output):
    if reference.shape!=output.shape or not np.isfinite(output).all():
        raise ValueError("invalid geometry")
    pos,width,ramp=[],[],[]
    result=dict(lost=0,extra=0,edge_n=0,output_n=0,lines=0,split=0,vanished=0,
                width_missing=0,missing_transition=0,new_transition=0,valid_transition=0)
    for ref,got in zip(reference.reshape(-1,reference.shape[-1]),output.reshape(-1,output.shape[-1])):
        a,up=s.detect(ref)
        b,face=s.detect(got)
        if len(a)==len(b)==0:
            continue
        paired=match(a,up,b,face)
        ar=transitions(ref,a,up)
        br=transitions(got,b,face)
        result["edge_n"]+=len(a)
        result["output_n"]+=len(b)
        result["lost"]+=len(a)-len(paired)
        result["extra"]+=len(b)-len(paired)
        for i,left in enumerate(a):
            j=paired.get(i)
            if j is not None:
                pos.append(b[j]-left)
                if ar[i] is None and br[j] is not None:
                    result["new_transition"]+=1
            if ar[i] is not None:
                result["valid_transition"]+=1
                if j is None or br[j] is None:
                    result["missing_transition"]+=1
                else:
                    ramp.append(br[j]-ar[i])
            if not up[i] or i+1==len(a):
                continue
            result["lines"]+=1
            k=paired.get(i+1)
            if j is not None and k==j+1:
                width.append((b[k]-b[j])-(a[i+1]-left))
            else:
                result["width_missing"]+=1
                if j is not None and k is not None:
                    result["split"]+=1
                if not np.any(got[int(np.ceil(left)):int(np.floor(a[i+1]))+1]>=.5-1e-6):
                    result["vanished"]+=1
    result.update(position=s.stats(pos),width=s.stats(width),transition=s.stats(ramp))
    return result


def line_pass(row):
    return (row["edge_n"]>0 and not any(row[k] for k in
            ("lost","extra","split","vanished","width_missing","missing_transition","new_transition"))
            and all(row[k]["peak"] is None or row[k]["peak"]<=.1 for k in ("position","width","transition")))


def variants(name,u,v):
    if name=="wire":
        return abs(u-.027*v*v+1.1*np.sin(.31*v))<.61
    if name=="fence":
        p=(u+.41*v+1.7*np.sin(.16*v))%8
        return (abs(u)<18)&((abs(p-4)<.77)|(abs(v+4)<.78))
    if name=="hair":
        return np.minimum.reduce([abs(u-3*k-1.7*np.cos(v*.32+.66*k))
                                  for k in range(-3,4)])<.53
    if name=="reticle":
        return (abs(np.hypot(u,v)-9.1)<.62)|((abs(abs(u)-5.3)<2.8)&(abs(v)<.62))
    if name=="cable":
        return (abs(u-.18*v-2.4*np.cos(v*.25))<.96)|(abs(u+.39*v-5.8)<1.21)
    if name=="leaf":
        center=u+3*np.cos(v*.23)
        return (abs(v)<12)&(abs(center)<3.4*(1-abs(v/13)))&(abs(center-.4)>.46)
    if name=="type":
        return s.glyph((u-.24*v)*.64,v*.56)
    if name=="slanted":
        return (abs(v)<13)&(abs(u-.87*v)<.67)
    raise ValueError(name)


def pattern(name,variant):
    if variant in ("near","far"):
        q=s.coverage(name,1.35 if variant=="near" else .75)
        a,b=[.035,.029,.016],[.84,.78,.69]
        if name in ("fence","hair","cable","type"):
            a,b=b,a
        if name=="leaf":
            a,b=[.53,.72,.85],[.014,.19,.055]
        path=s.DELTA
    else:
        path=PATH
        j,i=np.indices((29,57),dtype="f")
        u,v=i-27-path[:,None,None],j-14
        q=np.zeros_like(u,dtype="f")
        for a in (np.arange(8)-3.5)/8:
            for b in (np.arange(8)-3.5)/8:
                q+=variants(name,u+a,v+b)
        q/=64
        a,b=([.035,.045,.070],[.19,.12,.078]) if variant=="dim" else ([.74,.63,.52],[.012,.092,.18])
    a,b=np.array(a,"f"),np.array(b,"f")
    return (a+q[...,None]*(b-a)).astype("f"),a,b,path


def align_moving(errors,path):
    grid=np.arange(5,errors.shape[2]-6)[None,None,:]+path[:,None,None]
    start=grid.astype(int)
    part=grid-start
    frame=np.arange(len(errors))[:,None,None]
    rows=np.arange(errors.shape[1])[None,:,None]
    return errors[frame,rows,start]*(1-part)+errors[frame,rows,start+1]*part


def motion(fn,name,variant):
    image,a,b,path=pattern(name,variant)
    view=lambda x:x.swapaxes(1,2) if variant=="bright" else x
    result=dict(sequence=path.tolist(),sha256=s.sha(image.tobytes()),signals={})
    for mode in SIGNALS:
        x,pre,y=map(view,response(fn,view(image),mode))
        q,z=s.project(x,a,b),s.project(y,a,b)
        line=lines(q,z)
        aligned=align_moving((y-x)@L,path)
        line.update(flicker=s.stats(np.diff(aligned,axis=0)),return_error=s.stats(aligned[-1]-aligned[0]),
                    valid_n=int(np.count_nonzero(q>.1)),light=s.stats((y-x)@L),
                    chroma=s.stats((y-x)-((y-x)@L)[...,None]),excess=s.stats(pre-pre.clip(0,1)))
        if variant in ("near","far"):
            prior=s.edges(q,z)
            line["legacy"]={k:prior[k] for k in ("edge_n","lines","lost","extra","doubled","vanished")}
        line["pass"]=line["valid_n"]>=64 and line_pass(line) and line["return_error"]["peak"]<=5e-5
        result["signals"][mode]=line
    return result


def signed(values,length):
    v=np.maximum(values,0.)
    over=int(np.count_nonzero(v>.001))
    return dict(peak=float(v.max()),p95=float(np.percentile(v,95)),area=float((v>1e-6).mean()),
                over=over,over_fraction=over/v.size,width=over/length,energy=float(v@v),
                integral_width=float(v.sum()/length))


def sides(x,y,d,band):
    result={}
    error=(y-x).astype(float)
    for name,sign in (("a",-1),("b",1)):
        own=d*sign>0
        other=d*sign<0
        far=d*sign>band
        zone=own&~far
        if not far.any() or not zone.any():
            raise ValueError("empty plateau")
        bias=error[far].mean(0)
        residual=error[zone]-bias
        vector=x[other].mean(0,dtype=float)-x[own].mean(0,dtype=float)
        norm=vector@vector
        luma=residual@L
        projection=(residual@vector)/norm
        length=zone.sum()/band
        result[name]=dict(n=int(zone.sum()),far=int(far.sum()),bias=bias.tolist(),length=length,
                          light=signed(luma,length),dark=signed(-luma,length),
                          toward_neighbor=signed(projection,length),away=signed(-projection,length),
                          orthogonal_rms=float(np.sqrt(np.mean((residual-projection[:,None]*vector)**2))),
                          rgb_peak=np.max(abs(residual),axis=0).tolist())
    return result


def shift_response(x,y,key):
    color,direction,sign=key.split(":")
    a,b=map(np.asarray,phase2.COLORS[color])
    def scan(img):
        plane=s.project(img,a,b)
        if direction=="y":
            plane=plane.T
        return (plane[:,::-1] if sign=="-1" else plane)[8:-8]
    measured=lines(scan(x),scan(y))
    if direction=="diag":
        for kind in ("position","width","transition"):
            for field in ("peak","mean","p95","p99"):
                if measured[kind][field] is not None:
                    measured[kind][field]/=2**.5
    # The diagonal step is a sampled staircase. Orthogonal distances use 1/sqrt(2).
    measured["pass"]=line_pass(measured)
    return measured


def halos(fn,mode):
    names,x,d=phase2._cases(128)
    x,pre,y=response(fn,x,mode)
    rows={}
    for name,source,before,image,dist in zip(names,x,pre,y,d):
        a,b=map(np.asarray,phase2.COLORS[name.split(":")[0]])
        lo,hi=source.min((0,1)),source.max((0,1))
        outside=(before-hi).clip(min=0)+(lo-before).clip(min=0)
        rows[name]=dict(pre=sides(source,before,dist,32),post=sides(source,image,dist,32),
                        outside_input=s.stats(outside),clipped=int(((before<0)|(before>1)).sum()),
                        edge=shift_response(source,image,name))
    return rows


def geometry(fn,mode):
    all_sizes={}
    offsets=[(i,j) for i in range(4) for j in range(4)]+[(4,0),(0,4),(4,4)]
    for h,w in ((72,88),(79,103)):
        y,x=np.indices((h,w))
        image=np.stack((.14+.7*(x>w//2+(y%13)-6),.33+.2*np.cos(x*.11+y*.3),
                        .17+.36*((x+3*y)%7>3)),axis=-1)[None].astype("f")
        def infer(a):
            return response(fn,a,mode)[2]
        base=infer(image)
        shifts=[]
        inner=(y>=PAD)&(x>=PAD)&(y<h-PAD)&(x<w-PAD)
        data=np.concatenate([np.pad(image,((0,0),(j,4-j),(i,4-i),(0,0)),mode="edge") for i,j in offsets])
        for (i,j),frame in zip(offsets,infer(data)):
            err=frame[j:j+h,i:i+w]-base[0]
            shifts.append(dict(dx=i,dy=j,inner=s.stats(err[inner]),border=s.stats(err[~inner])))
        cut=np.empty_like(base)
        for a in range(0,h,39):
            for b in range(0,w,41):
                t,l=max(a-PAD,0),max(b-PAD,0)
                patch=infer(image[:,t:a+39+PAD,l:b+41+PAD])
                cut[:,a:a+39,b:b+41]=patch[:,a-t:a-t+39,b-l:b-l+41]
        seam=((x%41<=1)|(x%41>=39)|(y%39<=1)|(y%39>=37))&(x>=2)&(y>=2)
        all_sizes[f"{w}x{h}"]=dict(shifts=shifts,tile=s.stats(base-cut),seam=s.stats((cut-base)[:,seam]))
    groups=[m["inner"] for g in all_sizes.values() for m in g["shifts"]]
    groups+=[g[k] for g in all_sizes.values() for k in ("tile","seam")]
    peak=max(q["peak"] for q in groups)
    p99=max(q["p99"] for q in groups)
    return {"sizes":all_sizes,"p99":p99,"peak":peak,"pass":peak<=5e-5 and p99<=1e-5}


def colors(fn,mode):
    neutral=np.full((1,48,48,3),.1,"f")
    neutral[:,:,24:]=.8
    raw,pre,out=response(fn,neutral,mode)
    identity=s.photometry(raw,pre)
    identity.update(absolute=s.stats(out-raw),channel_range=s.stats(np.ptp(out,-1)),
                    pre_absolute=s.stats(pre-raw),pre_range=s.stats(np.ptp(pre,-1)),
                    post=s.photometry(raw,out))
    panel={}
    # Two independent flat exposure anchors, a smooth specular spot and a thin colored line.
    j,i=np.indices((63,79),dtype="f")
    t=np.exp(-((i-37.125)**2+(j-27.5)**2)/24.)
    for name,bg,fg in (("skin",[.16,.062,.032],[.77,.42,.235]),
                       ("black",[.003,.008,.009],[.04,.065,.10]),
                       ("hot",[.12,.08,.04],[.999,.965,.94]),
                       ("saturated",[.9,.035,.3],[.008,.94,.76])):
        x=np.asarray(bg)+t[...,None]*(np.asarray(fg)-bg)
        seq=np.stack((x,np.where((abs(i-j*.63-4)<.6)[...,None],fg,x)))
        base,before,y=response(fn,seq,mode)
        sat=lambda q:np.ptp(q,axis=-1)/q.max(axis=-1).clip(min=1e-6)
        vec=lambda q:np.stack((2*q[...,0]-q[...,1]-q[...,2],np.sqrt(3)*(q[...,1]-q[...,2])),axis=-1)
        alpha,beta=vec(y),vec(base)
        valid=(np.linalg.norm(alpha,axis=-1)>.01)&(np.linalg.norm(beta,axis=-1)>.01)
        cross=alpha[...,0]*beta[...,1]-alpha[...,1]*beta[...,0]
        hue=np.degrees(np.arctan2(cross,(alpha*beta).sum(-1)))
        diff=y-base
        panel[name]=dict(post=s.photometry(base,y),raw=s.photometry(base,before),
                         saturation=s.stats(sat(y)-sat(base)),hue_degrees=s.stats(hue[valid]),
                         chroma=s.stats(diff-(diff@L)[...,None]),tone=s.stats(diff@L),
                         pre_overbright=int(((before@L)>1.).sum()),
                         oversaturated=int(((sat(y)>.99)&(sat(base)<=.99)).sum()),
                         bloom=lines(s.project(base[:1,27:28],np.array(bg),np.array(fg)),
                                     s.project(y[:1,27:28],np.array(bg),np.array(fg))))
    return dict(gray=identity,panel=panel)


def family_table(rows,mode):
    table={}
    for stat in ("lost","extra","vanished","split","position","width","transition","flicker"):
        groups={}
        for name,cases in rows.items():
            source=[v["signals"][mode] for v in cases.values()]
            def metric(f):
                if stat in ("position","width","transition","flicker"):
                    return f[stat]["mean"]
                n=f["lines"] if stat in ("vanished","split") else f["edge_n"]
                return f[stat]/n if n else None
            sample=[metric(f) for f in source]
            if None not in sample:
                groups[name]=float(np.mean(sample))
        values=list(groups.values())
        key=max(groups,key=groups.get) if groups else None
        out=dict(families=len(values),by_family=groups,mean=None,ci=None,worst=key)
        if values:
            sim=np.random.default_rng(2027).choice(values,(4000,len(values))).mean(1)
            out.update(mean=float(np.mean(values)),ci=np.percentile(sim,[2.5,97.5]).tolist())
        table[stat]=out
    return table


def summary(mode,step,p1,lines_by_family,alignment,color,legacy):
    rows=[v["signals"][mode] for cases in lines_by_family.values() for v in cases.values()]
    initial=[q["legacy"] for q in rows if "legacy" in q]
    totals=p1["totals" if mode=="fp32" else "screen_totals"]
    detail=p1["by_case" if mode=="fp32" else "screen_cases"]
    extras=sum(t["error"][k]["extra_n"] for t in detail.values()
               for k in ("left","right","width","left_transition","right_transition"))
    q=color["gray"]
    peaks={f"{stage}_{key}":max(v[stage][side][key]["peak"] for v in step.values() for side in ("a","b"))
           for key in ("light","dark") for stage in ("pre","post")}
    conditions=dict(
        p1=totals["calibrated"]==totals["rows"]==10080 and not extras
            and not any(totals[k] for k in ("position_over","width_over","transition_over",
                "width_missing","transition_missing","double","loss","lost_runs")),
        neutral=not (q["post"]["white"] or q["post"]["black"]) and
            max(q[k]["peak"] for k in ("absolute","channel_range","pre_absolute","pre_range"))<=.001,
        steps=all(v["edge"]["pass"] for v in step.values()),
        legacy_halo=legacy["bright_peak"]<=LIMITS["bright"] and legacy["dark_peak"]<=LIMITS["dark"],
        extended_halo=all(peaks[stage+"_light"]<=LIMITS["bright"] and peaks[stage+"_dark"]<=LIMITS["dark"]
                           for stage in ("pre","post")),
        lines=all(v["pass"] for v in rows),alignment=alignment["pass"],
        colors=not any(p["post"][k] for p in color["panel"].values() for k in ("white","black")))
    return dict(checks=conditions,passed=all(conditions.values()),peaks=peaks,
                legacy_peaks=dict(bright=legacy["bright_peak"],dark=legacy["dark_peak"]),
                p1=totals,p1_extra=extras,
                ordered={k:sum(v[k] for v in rows) for k in
                         ("edge_n","lost","extra","lines","split","vanished","missing_transition","new_transition")},
                old={k:sum(v[k] for v in initial) for k in ("edge_n","lines","lost","extra","doubled","vanished")},
                family_stats=family_table(lines_by_family,mode))


def assess(fn):
    p1=s.profiles(fn)
    cases={name:{kind:motion(fn,name,kind) for kind in ("near","far","dim","bright")} for name in s.FAMILIES}
    measures,stats={},{}
    for mode in SIGNALS:
        history=[]
        def simulate(x):
            result=response(fn,x,mode)[2]
            if mode=="srgb8" and x.shape==(18,40,40,3):
                history.append(result)
            return result
        sweep=phase2.sweep(simulate)
        if mode=="srgb8":
            # phase2.sweep internally compares against unquantized X. Keep its
            # shifted inputs and recompute halo baselines against equal codes.
            names,x,d=phase2._cases(36)
            area=(slice(None),slice(6,-6),slice(6,-6))
            for entry,replay in zip(sweep["shifts"],history,strict=True):
                i,j=entry["dx"],entry["dy"]
                out=replay[:,j:j+36,i:i+36]
                entry["halos"]=phase2._halos(out[area],transfer(x,mode)[area],d[area])
            sweep["bright_peak"]=max(q[0] for e in sweep["shifts"] for q in e["halos"])
            sweep["dark_peak"]=max(q[1] for e in sweep["shifts"] for q in e["halos"])
            sweep["subpixel_target"]="continuous_unquantized_control"
        side=halos(fn,mode)
        align=geometry(fn,mode)
        panel=colors(fn,mode)
        stats[mode]=summary(mode,side,p1,cases,align,panel,sweep)
        measures[mode]=dict(steps=side,alignment=align,colors=panel,legacy_phase=sweep)
    return dict(p1=p1,moving=cases,transfers=measures,palette=s.colors(fn),grey=s.gray(fn),summary=stats)


def run(model_path):
    torch.set_num_threads(1)
    path=Path(model_path)
    digest=sha(path)
    net=radiance.load(path)
    record=assess(lambda a:radiance.pre(net,np.ascontiguousarray(a,dtype="f")))
    if sha(path)!=digest:
        raise ValueError("model changed")
    files=[Path(__file__),HERE/"ON-KAYIT.md",Path(s.__file__),Path(phase2.__file__),
           Path(s.profile2.__file__),Path(radiance.__file__),s.ROOT/"game/proof.py"]
    if net.version!=1:
        import contextnet
        files.append(Path(contextnet.__file__))
    if net.version in (13,14):
        import frame,photometry
        files.extend((Path(frame.__file__),Path(photometry.__file__)))
    if net.version==14:
        import projection
        files.append(Path(projection.__file__))
    record.update(sha256=digest,label=path.stem,version=net.version,scope="dev synthetic X=T",
                  synthetic=True,blind=False,tile_context=PAD,tools={p.name:sha(p) for p in files})
    record["pass"]=all(q["passed"] for q in record["summary"].values())
    return record


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():
        parser.error("Use a new result path")
    record=run(args.model)
    data=json.dumps(record,allow_nan=False,separators=(",",":")).encode()
    with args.out.open("xb") as output:
        output.write(gzip.compress(data,mtime=0) if args.out.suffix==".gz" else data)
    print(json.dumps({k:record[k] for k in ("label","sha256","pass","summary")},allow_nan=False))
