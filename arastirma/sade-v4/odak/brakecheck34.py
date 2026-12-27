"""Harbor 3,00 · doğrulanmış ham kayıtlardan fren anı ve merkez izleri. Yalnız okur."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

D = Path(__file__).resolve().parent
where = list(sys.path)
try:
    sys.path.insert(0,str(D))
    import brakephase31 as prior
finally:
    sys.path[:] = where
H, B, require = prior.h, prior.B, prior.require
E = D/"evidence"
ROOT = Path("/workspace/scratch")
CENTRES = ((68,107),(69,108))
CASES = tuple(net+"/"+case for net in H.R.NETS for case in B.CASES)
PINS = {
    "28": (prior.SOURCE["evidence/harbor28_record.json"],prior.SOURCE["evidence/harbor28_score.json"]),
    "31a": ("38448055e853323f4a92bd0e2092f3afc44112e137fb9cfd5ebd453801b03070",
            "f0ae76df222f13055932d0750b54de987d3a1fad1a5857aea71d3bb08c47917b"),
    "32a": ("ab1883efe8a1d423687e239c1ca498a315ba3ee61dec15f0b64bdcb5e469e175",
            "5c493e1e83a78b77c93fefddd1140649509122713eb0181fe4d8484f7bf04e41")
}
KEEP = {"28":("V3","shuttle"),"31a":("pinion",),"32a":("heddle",)}
SIDES = ("scene","control","paired")
REFERENCE = "heddle"


def digest(a):
    return sha256(np.ascontiguousarray(a)).hexdigest()


def check_score(tag,root,old,explicit=None):
    """Yeni kayıtlar için depoda sabit iki eş ya da iki açık kimlik gerekir."""
    rec_path=root/"record.json"
    score_path=(root.parent if tag=="28" else root)/"score.json"
    pins=PINS.get(tag) or explicit
    if not pins:
        pins=tuple(H.R.digest(E/f"harbor{tag}_{k}.json") for k in ("record","score"))
    rh,sh=pins
    H.R.verify(rec_path,rh)
    H.R.verify(score_path,sh)
    record=H.R.read(rec_path)
    score=H.R.read(score_path)
    if tag=="28":
        H.check_previous(score,H.old_pins(rh,sh))
    else:
        require(H.verify(score,old,*PINS["28"]) and record["previous"]==score["previous"],tag+" tekrar")
    live=score.get("live",score["names"])
    methods=[r for r in score["methods"] if r["name"] in live]
    require(score["record_sha256"]==rh and score["strength"]==3. and tuple(score["records"])==CASES
            and record["methods"]==methods and [m["name"] for m in methods]==live and live[0]=="V3"
            and all(record[f]==score[f] for f in ("host","files","manifest_sha256","prepared_sha256","sources")),
            tag+" kayıt")
    for k in ("input","manifest","prepared"):
        H.R.verify(root/(k+".json"),score[k+"_sha256"])
    for net in H.R.NETS:
        for ext,col in (("bin","trace"),("txt","log")):
            H.R.verify(root/(net+"."+ext),score["files"][net][col])
    return score,dict(record=rh,score=sh,live=live)


def bank(add=(),root=ROOT,pins=None):
    require(len(set(add))==len(add) and set(add)<= {"33a","34a"} and set(pins or {})<=set(add),"ek grup")
    H.R.verify(D/"brakephase31.py","d508709e363bd14c10e8ae7a7c203039f1d5f8a7c3fd1c4ef4af1fac522051cd")
    for f,pin in prior.SOURCE.items():
        H.R.verify(D/f,pin)
    cases={tag:{} for tag in CASES}
    provenance={}
    old=None
    for group in (*KEEP,*add):
        path=root/("harbor"+("28a" if group=="28" else group))/"run"
        score,source=check_score(group,path,old,(pins or {}).get(group))
        provenance[group]=source
        if old is None:
            old=score
        live=source["live"]
        chosen=KEEP.get(group,live[1:])
        require(chosen and set(chosen)<=set(live),"yöntemler")
        for net in H.R.NETS:
            for case,blocks in B.blocks(path/(net+".bin"),live):
                key=net+"/"+case
                data=cases[key]
                row=score["records"][key]
                for name,a in zip(live,blocks,strict=True):
                    require(digest(a)==row["sha"][name]==score["files"][net]["cases"][case][name],key+name)
                    if name=="V3" and data:
                        require(np.array_equal(a,data[name]),"V3 baytları")
                    if name in chosen:
                        require(name not in data,"yinelenen yöntem "+name)
                        data[name]=a
                        validate_counts(a,data["V3"],row,name)
    return cases,provenance


def signals(pair):
    """[2, yaş, merkez, RGB]. Tüm işlemler çıkarma öncesinde işaretli."""
    e,c=np.asarray(pair,dtype=np.int32)
    step=np.diff(np.stack((e,c,e-c)),axis=1)
    colour=step[...,::2]-step[...,1:2]
    return dict(rgb=abs(step).max(-1),colour=abs(colour).max(-1),energy=(step[2]**2).sum(-1))


def validate_counts(pair,ref,row,name):
    p,v=signals(pair),signals(ref)
    require(p["energy"].sum(1).tolist()==row["scores"][name]["all"]["movement"],name+" enerji")
    for i,side in enumerate(SIDES):
        for k,metric in (("rgb","step"),("colour","colour")):
            stable=v[k][i]==0
            stats=row["jumps"][name][side][metric]
            require(stats["stable"]==stable.sum(1).tolist() and
                    stats["new"]==(stable & (p[k][i]>1)).sum(1).tolist(),name+" "+side+" "+metric)


def geometry(case,spec):
    xyz,masks,view=prior.verify_scene(case,spec)
    x,y,start=xyz.T
    s,e=B.parts(case)
    t=start+np.arange(B.AGES-1)[:,None]
    brake=prior.previous.motion(view)["braking"][t]
    levels=np.stack([B.wall(s,B.tick(e,i))[y,x] for i in range(B.LENGTH)])
    same=(levels[1:]==levels[:-1]).all(-1)[t,np.arange(len(x))]
    return dict(xyz=xyz,view=view,t=t,brake=brake,same=same,dark=masks["dark"],input=levels)


def interval(g,u,i):
    x,y,start=g["xyz"][i].tolist()
    t=int(g["t"][u,i])
    v=g["view"]
    return dict(x=x,y=y,index=int(i),frames=[t,t+1],ages=[int(u)+1,int(u)+2],
                screen_x=[int((x-v[j])%B.W) for j in (t,t+1)],
                motion=[int(v[j]-v[j-1]) for j in (t,t+1)],braking=bool(g["brake"][u,i]),
                dark=bool(g["dark"][i]),same_input=bool(g["same"][u,i]))


def point(g,data,i):
    x,y,t=g["xyz"][i].tolist()
    frames=np.arange(t,t+B.AGES)
    row=dict(x=x,y=y,index=i,frames=frames.tolist(),screen_x=((x-g["view"][frames])%B.W).tolist(),
             input=g["input"][frames,i].tolist(),braking=g["brake"][:,i].tolist(),methods={})
    v=signals(data["V3"][:,:,i:i+1])
    for name,a in data.items():
        p=a[:,:,i:i+1]
        e,c=p[:,:,0].astype(np.int32)
        d=signals(p)
        jump=(v["colour"]==0)&(d["colour"]>1)
        row["methods"][name]=dict(event=e.tolist(),control=c.tolist(),residual=(e-c).tolist(),
            movement=d["energy"][:,0].tolist(),colour=d["colour"][:,:,0].tolist(),jump=jump[:,:,0].tolist())
    return row


def columns(pair,ref,v3):
    a,b,v=signals(pair),signals(ref),signals(v3)
    colour=a["colour"]
    stable=v["colour"]==0
    jump=stable & (colour>1)
    old=stable & (b["colour"]>1)
    delta=a["energy"]-b["energy"]
    cols=dict(energy=a["energy"],gain=np.maximum(0,-delta),loss=np.maximum(0,delta),
              better=delta<0,worse=delta>0,also_clean=jump[0]&(colour[1]>1),
              **{side+"_"+k:value for j,side in enumerate(SIDES) for k,value in (
                  ("stable",stable[j]),("jump",jump[j]),("added",jump[j]&~old[j]),("gone",~jump[j]&old[j]),
                  ("rgb_jump",(v["rgb"][j]==0)&(a["rgb"][j]>1)))})
    return cols,(pair!=ref).any(-1)


def reduce(cols,changed,mask):
    # İki fren aralığı aynı kareye dokunuyorsa pikseli bir kez say.
    ends=np.vstack((mask,np.zeros_like(mask[:1])))
    ends[1:] |= mask
    counts={k:int(a[mask].sum()) for k,a in cols.items()}
    counts.update(n=int(mask.sum()),endpoints=int(ends.sum()),
                  event_changed=int(changed[0][ends].sum()),control_changed=int(changed[1][ends].sum()))
    return counts


def worst(g,cols,mask,colour):
    out={}
    for key in ("energy","loss","gain","scene_added","control_added"):
        values=np.where(mask,cols[key],0)
        if key.endswith("_added"):
            values=values*colour[SIDES.index(key.split("_")[0])]
        u,i=np.unravel_index(int(values.argmax()),values.shape)
        out[key]=dict(**interval(g,u,i),value=int(values[u,i])) if values[u,i]>0 else None
    return out


def analyse(data,g,old):
    braking=g["brake"]
    subsets={"all_steps":np.ones_like(braking),"braking":braking,"dark_same":braking&g["dark"]&g["same"]}
    for t in np.unique(g["t"][braking]):
        subsets[f"frames_{t}_{t+1}"]=braking&(g["t"]==t)
    for age in range(B.AGES-1):
        subsets[f"ages_{age+1}_{age+2}"]=braking&(np.arange(B.AGES-1)[:,None]==age)
    rows={k:{} for k in subsets}
    peaks={}
    for name,a in data.items():
        cols,changed=columns(a,data[REFERENCE],data["V3"])
        for k,mask in subsets.items():
            rows[k][name]=reduce(cols,changed,mask)
        peaks[name]=worst(g,cols,braking,signals(a)["colour"])
    for group,methods in rows.items():
        for v in methods.values():
            require(v["energy"]==methods[REFERENCE]["energy"]+v["loss"]-v["gain"]
                    and all(v[q+"_jump"]==methods[REFERENCE][q+"_jump"]+v[q+"_added"]-v[q+"_gone"]
                            for q in SIDES),group+" ayrım")
    for k,truth in (("braking",old["motion"]["braking"]),("dark_same",old["cross"][prior.CROSS])):
        shuttle=rows[k]["shuttle"]
        for field,label in (("n","n"),("scene_stable","stable"),("scene_jump","jump"),
                            ("also_clean","also_clean"),("energy","shuttle")):
            require(shuttle[field]==truth[label],k+" Shuttle "+field)
        require(rows[k]["V3"]["energy"]==truth["v3"],k+" V3")
    return dict(groups=rows,peaks=peaks)


def combine(records,tags,group):
    first=records[tags[0]]["groups"][group]
    return {m:{k:sum(records[t]["groups"][group][m][k] for t in tags) for k in v} for m,v in first.items()}


def collect(add=(),root=ROOT,pins=None):
    cases,source=bank(add,root,pins)
    truth=H.R.read(E/"harborphase30.json")["records"]
    spec=H.R.read(H.INPUT)["cases"]
    records={}
    for case in B.CASES:
        g=geometry(case,spec[case])
        for net in H.R.NETS:
            tag=net+"/"+case
            row=records[tag]=analyse(cases[tag],g,truth[tag])
            if case=="shade/fps24":
                ids={tuple(v[:2]):j for j,v in enumerate(g["xyz"])}
                row["points"]=[point(g,cases[tag],ids[xy]) for xy in CENTRES]
                require(all(q["frames"][0]==3 for q in row["points"]),"açılma zamanı")
    records={k:records[k] for k in CASES}
    groups=["all_steps","braking","dark_same",*(f"ages_{i}_{i+1}" for i in range(1,B.AGES))]
    totals={a:{k:combine(records,tags,k) for k in groups}
            for a,tags in [("all",CASES),*((n,[c for c in CASES if c.startswith(n+"/")]) for n in H.R.NETS)]}
    warnings={}
    for m in totals["all"]["braking"]:
        warnings[m]={}
        for ref in (REFERENCE,"V3"):
            changes={}
            for tag in CASES:
                z=records[tag]["groups"]["braking"]
                changes[tag]={k:z[m][k]-z[ref][k] for k in ("energy","scene_jump","control_jump")}
            warnings[m][ref]={k:{t:q[k] for t,q in changes.items() if q[k]>0} for k in changes[CASES[0]]}
    return dict(source=source,reference=REFERENCE,script=H.R.digest(Path(__file__)),
                input=H.BASE["input"],strength=3.,totals=totals,worse_cases=warnings,records=records)


def show(doc):
    for label in ("all",*H.R.NETS):
        for phase in (("all_steps","braking","dark_same") if label=="all" else ("braking","dark_same")):
            group=doc["totals"][label][phase]
            ref=group[REFERENCE]
            print(label,phase,"adım",ref["n"],"V3 sabit olay / temiz",ref["scene_stable"],ref["control_stable"],
                  "tekil uç",ref["endpoints"])
            print("Yöntem       Enerji   Olay>1 Temiz>1    Giden   Gelen   RGBΔ-O   RGBΔ-T  Kayıp  Kazanç")
            for name,v in group.items():
                print(f"{name:10}",*(f"{v[k]:7}" for k in ("energy","scene_jump","control_jump","scene_gone",
                    "scene_added","event_changed","control_changed","loss","gain")))
    for net in H.R.NETS:
        for p in doc["records"][net+"/shade/fps24"]["points"]:
            print(net,"dünya",p["x"],p["y"],"kareler",p["frames"],"ekran x",p["screen_x"])
            for name,v in p["methods"].items():
                seq=["%d,%d,%d"%tuple(x)+"/%d,%d,%d"%tuple(y) for x,y in zip(v["event"],v["control"])]
                print(f"{name:10}"," ".join(seq),v["movement"],"olay sıçraması",
                      [a+2 for a,j in enumerate(v["jump"][0]) if j])
    for m,checks in doc["worse_cases"].items():
        if m in ("V3","shuttle","pinion"):
            continue
        for ref,metrics in checks.items():
            for metric,bad in metrics.items():
                if bad:
                    print("Artış",m,ref,metric,dict(sorted(bad.items(),key=lambda z:-z[1])))


def parse_pin(value):
    tag,sep,raw=value.partition("=")
    pins=raw.split(":")
    if not sep or len(pins)!=2 or any(len(k)!=64 or set(k)-set("0123456789abcdef") for k in pins):
        raise argparse.ArgumentTypeError("GRUP=kayıt_sha256:puan_sha256")
    return tag,tuple(pins)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=ROOT)
    parser.add_argument("--add",nargs="+",choices=("33a","34a"),default=[])
    parser.add_argument("--pin",type=parse_pin,action="append",default=[])
    parser.add_argument("--json",action="store_true")
    args=parser.parse_args()
    require(len(dict(args.pin))==len(args.pin),"çift kimlik")
    doc=collect(args.add,args.root,dict(args.pin))
    if args.json:
        print(json.dumps(doc,separators=(",",":"),allow_nan=False))
    else:
        show(doc)


if __name__=="__main__":
    main()
