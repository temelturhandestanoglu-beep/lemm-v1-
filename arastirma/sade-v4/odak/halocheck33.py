"""Harbor 31a ve 33a. Pinion'a göre taşmanın ve işaretli adımın adresini çöz."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

D=Path(__file__).resolve().parent
before=list(sys.path)
try:
    sys.path.insert(0,str(D))
    import harborrun29 as h
finally:
    sys.path[:]=before

B,require=h.B,h.require
OUT=D/"evidence/halocheck33.json"
ROOT=Path("/workspace/scratch")
PINS={
    "harborrun29.py":"5ff99f0157a9caae53668ad2e8254e59869a7e2c39370841c9bf48206327e47d",
    "harbor28fix.py":"dc47a223361e9353f135c4e698a2775975c18ec927d62aabdcf430aa2a5f1744",
    "phaseveilscore.py":"f22d2566185568c955fee3a0a063a4db499f96ce76aada1a1d76111a6b92a803",
    "evidence/harbor28_input.json":h.BASE["input"],
    "evidence/harbor31a_record.json":"38448055e853323f4a92bd0e2092f3afc44112e137fb9cfd5ebd453801b03070",
    "evidence/harbor31a_score.json":"f0ae76df222f13055932d0750b54de987d3a1fad1a5857aea71d3bb08c47917b",
    "evidence/harbor33a_record.json":"85ce2488d2a5f071760115205b9f55878e0029f6a7664759b96c9b0d854fe49b",
    "evidence/harbor33a_score.json":"ac7471763db00f590e5b139a6a6dc9936efb163804e7e337655fc282ff5f8bb5",
}
GROUPS={"31a":("V3","pinion","spindle","capstan"),"33a":("V3","pawl","ratchet","axle")}
WEIGHTS=np.array([2126,7152,722],np.int32)
UNIT=10000
REF="pinion"


def read(root):
    for f,pin in PINS.items():
        h.R.verify(D/f,pin)
    arrays={}
    stats={}
    for group,methods in GROUPS.items():
        src=root/("harbor"+group)/"run"
        score=h.R.read(src/"score.json")
        record=h.R.read(src/"record.json")
        for label in ("score","record"):
            h.R.verify(src/(label+".json"),PINS["evidence/harbor"+group+"_"+label+".json"])
        require(score["purpose"]=="development" and score["strength"]==3. and tuple(score["live"])==methods
                and score["input_sha256"]==h.BASE["input"] and record["files"]==score["files"]
                and score["record_sha256"]==PINS["evidence/harbor"+group+"_record.json"]
                and record["methods"]==[m for m in score["methods"] if m["name"] in methods],group)
        for net in h.R.NETS:
            f=src/(net+".bin")
            h.R.verify(f,record["files"][net]["trace"])
            for case,block in B.blocks(f,methods):
                key=net+"/"+case
                data=arrays.setdefault(key,{})
                checks=stats.setdefault(key,{})
                row=score["records"][key]
                for m,p in zip(methods,block,strict=True):
                    require(sha256(p).hexdigest()==row["sha"][m]==record["files"][net]["cases"][case][m],m)
                    old=checks.get(m)
                    value=dict(halo=row["halo"]["stats"][m],scores=row["scores"][m]["all"],
                               jumps=row["jumps"][m]["scene"]["colour"],patches=row["halo"]["patches"])
                    if old is not None:
                        require(m=="V3" and value==old and np.array_equal(p,data[m]),"V3")
                    checks[m]=value
                    data[m]=p
    return arrays,stats


def windows(xyz):
    """Aynı karede açılan, hiçbir komşusu eksik olmayan 3×3 dünya pencereleri."""
    x,y,start=xyz.T
    table=np.full((B.H,B.W),-1,np.int32)
    table[y,x]=np.arange(len(x))
    j=np.stack([table[y+dy,x+dx] for dy in (-1,0,1) for dx in (-1,0,1)],axis=1)
    i=np.flatnonzero(((j>=0)&(start[j]==start[:,None])).all(1))
    i=i[np.argsort(start[i],kind="stable")]
    return i,j[i]


def halo_sign(e,low,high):
    return np.maximum(e-high,0)-np.maximum(low-e,0)


def signed(pair,ids,neighbours):
    e,c=pair.astype(np.int32)@WEIGHTS
    patch=c[:,neighbours]
    return halo_sign(e[:,ids],patch.min(-1),patch.max(-1))


def signals(pair):
    e,c=pair.astype(np.int32)
    residual=e-c
    delta=np.diff(residual,axis=0)
    energy=(delta**2).sum(-1)
    colour=abs(np.diff(e[...,::2]-e[...,1:2],axis=0)).max(-1)
    return residual,delta,energy,colour


def verify(a,expected,xyz,ids,offset,stable,quiet):
    over=abs(offset)>UNIT
    added=over&stable
    stats=dict(over1=over.sum(1).tolist(),stable=stable.sum(1).tolist(),added=added.sum(1).tolist(),
               worst_added=h.S.peak(abs(offset),xyz,ids,added))
    require(expected["patches"]==len(ids) and expected["halo"]==stats,"taşma")
    r,d,m,c=signals(a)
    for field,values in (("absolute",abs(r)),("squared",r**2),("chroma",(r[...,::2]-r[...,1:2])**2),
                         ("movement",m)):
        require(values.reshape(len(values),-1).sum(1).tolist()==expected["scores"][field],field)
    jump=quiet&(c>1)
    require(expected["jumps"]["new"]==jump.sum(1).tolist()
            and expected["jumps"]["stable"]==quiet.sum(1).tolist(),"renk")
    return dict(raw=over,halo=added,delta=d,energy=m,jump=jump)


def changes(base,other):
    return dict(added=int((other&~base).sum()),gone=int((base&~other).sum()))


def compare(a,b,ref,q):
    mask=(a!=b).any(-1)
    dm=q["energy"]-ref["energy"]
    diff=(q["delta"]!=ref["delta"]).any(-1)
    return dict(event=int(mask[0].sum()),clean=int(mask[1].sum()),event_bytes=int((a[0]!=b[0]).sum()),
                clean_bytes=int((a[1]!=b[1]).sum()),energy=int(q["energy"].sum()),
                gain=int(-dm[dm<0].sum()),loss=int(dm[dm>0].sum()),
                equal_energy_changed_step=int((diff&(dm==0)).sum()),
                halo=int(q["halo"].sum()),jump=int(q["jump"].sum()),
                **{k+"_"+p:n for k in ("halo","raw","jump") for p,n in changes(ref[k],q[k]).items()})


def edits(a,b,xyz,case):
    out={}
    motion=B.parts(case)[1]
    for label,left,right in zip(("event","clean"),a,b,strict=True):
        u,i=np.nonzero((left!=right).any(-1))
        x,y,start=xyz[i].T
        frame=start+u
        sx=np.array([B.screen_x(motion,int(j),int(t)) for j,t in zip(x,frame)],np.int32)
        out[label]=np.column_stack((x,y,frame,u+1,sx,i,left[u,i],right[u,i])).tolist()
    return out


def history(case,i,u,j,xyz,patch,data):
    x,y,start=xyz[i].tolist()
    motion=B.parts(case)[1]
    frames=list(range(start-1,start+B.AGES))
    inputs=[]
    for t in frames:
        sx=B.screen_x(motion,x,t)
        row=dict(frame=t,screen_x=sx,covered=int(B.layers(motion)[t,y,x]))
        for label,event in (("event",True),("clean",False)):
            rgb,mv,depth=B.planes(case,t,event)
            row[label]=dict(rgb=rgb[y,sx,:3].tolist(),mv=mv[y,sx].tolist(),depth=float(depth[y,sx]))
        inputs.append(row)
    require(inputs[0]["covered"] and all(not v["covered"] and v["event"]==v["clean"] for v in inputs[1:]),
            "açılma")
    methods={}
    for m,a in data.items():
        p=a[:,:,i].astype(np.int32)
        r,d,energy,c=signals(p)
        neighbourhood=a[1,u,patch[j]].astype(np.int32)
        weights=neighbourhood@WEIGHTS
        value=p[0,u]@WEIGHTS
        lo,hi=int(weights.min()),int(weights.max())
        methods[m]=dict(event=p[0].tolist(),clean=p[1].tolist(),residual=r.tolist(),step=d.tolist(),
                        energy=energy.tolist(),colour=c.tolist(),control_3x3=neighbourhood.tolist(),
                        event_luma=int(value),lo=lo,hi=hi,signed=int(halo_sign(value,lo,hi)))
    return dict(x=x,y=y,age=u+1,index=i,frame=start+u,inputs=inputs,neighbours=xyz[patch[j]].tolist(),methods=methods)


def case_report(case,entry,data,checks):
    xyz,_=h.F.alignment(case,entry)
    require(np.array_equal(xyz,B.coordinates(case)),"dünya sırası")
    ids,patch=windows(xyz)
    stable=abs(signed(data["V3"],ids,patch))<=UNIT
    quiet=signals(data["V3"])[3]==0
    states={m:verify(a,checks[m],xyz,ids,signed(a,ids,patch),stable,quiet) for m,a in data.items()}
    summary={}
    positions={}
    changed=np.zeros_like(stable)
    for m,a in data.items():
        if m=="V3":
            continue
        summary[m]=compare(data[REF],a,states[REF],states[m])
        positions[m]=edits(data[REF],a,xyz,case)
        changed|=states[m]["halo"]^states[REF]["halo"]
    details=[history(case,int(ids[j]),int(u),int(j),xyz,patch,data) for u,j in zip(*np.nonzero(changed))]
    return dict(n=len(xyz),patches=len(ids),stable=int(stable.sum()),summary=summary,edits=positions,details=details)


def collect(root=ROOT):
    data,checks=read(root)
    spec=h.R.read(h.INPUT)["cases"]
    rows={tag:case_report(tag.split("/",1)[1],spec[tag.split("/",1)[1]],p,checks[tag]) for tag,p in data.items()}
    first=next(iter(rows.values()))
    totals={m:{field:sum(r["summary"][m][field] for r in rows.values()) for field in v}
            for m,v in first["summary"].items()}
    for row in totals.values():
        for k in ("halo","jump"):
            require(row[k]==totals[REF][k]+row[k+"_added"]-row[k+"_gone"],k)
        require(row["energy"]==totals[REF]["energy"]+row["loss"]-row["gain"],"enerji")
    return dict(unit=UNIT,weights=WEIGHTS.tolist(),strength=3.,reference=REF,
                edits_fields="x y frame age screen_x index ref_R ref_G ref_B new_R new_G new_B".split(),
                pins={**PINS,"halocheck33.py":h.R.digest(Path(__file__))},totals=totals,records=rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=ROOT)
    p.add_argument("--out",type=Path)
    args=p.parse_args()
    report=collect(args.root)
    if args.out:
        with args.out.open("x") as f:
            json.dump(report,f,separators=(",",":"),allow_nan=False)
            f.write("\n")
    else:
        require(h.R.read(OUT)==report,"kayıt eşliği")
    for m,v in report["totals"].items():
        print(m,v)


if __name__=="__main__":
    main()
