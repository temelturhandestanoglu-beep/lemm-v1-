"""Bilinen beş RGB8 yakalamasında grup sınırları ve sabit V3 adımları."""
import json
import os
from pathlib import Path
import sys
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[k]="1"
import numpy as np
import centerstats as cs
import wallreader as wr
from summary import D,read,sha

OUT=D/"evidence/blockrisk25.json"
RECORDS={
    "surface_orchard":"3b10b2b959e3ed33f773cce8198dd10b5e0b4a0d4ab3d18e48913f6e90e6ab9c",
    "weightstats":"975764538f3e89bee04993193f229eef961f69bdfc94749f42fc38efadf533f2",
    "transportstats":"199f2e64711547642745cec7b3402c9e6eefd4a4f46cc65b90b4738e1f836d27",
    "relay25stats":"c5626984782ee16cb872704978a8c62b9b7c0d21e6be6be42bba2779fefc467a",
    "reach25stats":"eca0bae04134ccccfba40094c37c5a15442a49831762fdcbdc0ef00cafc1c6b6"}
ORDER={"surface_orchard":wr.ARMS["surface_orchard"],"weightstats":wr.ARMS["weightstats"],
       "transportstats":("plum","odds","curve","bridge"),
       "relay25stats":("plum","link","chord","relay"),
       "reach25stats":("plum","cadence","reach","witness")}
NAMES=("V3","variance","bridge","relay","cadence","reach","witness")
VIEWS=("event","residual")
MODES=("rgb","chroma")


def pins():
    files=("blockrisk25.py","test_blockrisk25.py","centerstats.py","gladesurface.py",
           "orchardsurface.py","boughsurface.py","wallreader.py")
    return {k:sha(D/k) for k in files}


def documents():
    assert all(sha(D/("evidence/"+k+".json"))==value for k,value in RECORDS.items())
    return {k:read(k) for k in RECORDS}


def traces(docs):
    return {k:{n:s["capture"]["files"][n]["trace"] for n in wr.NETS} for k,s in docs.items()}


def checked(paths,docs,net):
    streams=[]
    for job,path in zip(RECORDS,paths,strict=True):
        expected=docs[job]["capture"]["files"][net]["trace"]
        raw=wr.checked((path/(net+".bin")).read_bytes(),expected)
        streams.append(wr.blocks(raw,len(ORDER[job])))
    for case,blocks in zip(wr.CASES,zip(*streams,strict=True),strict=True):
        label=net+"/"+case
        records={}
        for job,(key,batch) in zip(RECORDS,blocks,strict=True):
            row=docs[job]["records"][label]
            assert key==case
            for method,y in zip(ORDER[job],batch,strict=True):
                if method=="flag":continue
                wr.checked(y.tobytes(),row["sha"][method])
                wr.stats(y,row["scores"][method]["all"])
                if method=="plum":
                    if job=="surface_orchard":plum=y
                    else:assert np.array_equal(plum,y)
                elif job!="surface_orchard":
                    assert np.array_equal(y[1],plum[1])
                if method in NAMES:records[method]=y
        assert tuple(records)==NAMES
        xyz=cs.old.coordinates(case)
        flags=blocks[0][1][-1]
        wr.checked(flags.tobytes(),docs["weightstats"]["records"][label]["marker"])
        cs.old.planes(flags,xyz)
        yield label,xyz,records


def colour(x):
    # İşaretli hesap. Çıkışın son ekseni R−G ve B−G.
    return x[...,[0,2]]-x[...,1:2]


def view(y,k):
    u=y[0].astype(np.int32)
    return u if k=="event" else u-y[1]


def totals(mask,slot):
    # Her satır aynı yaşın yuva 0 ve 1 toplamı.
    one=(mask*slot).sum(1,dtype=np.int64)
    return np.column_stack((mask.sum(1,dtype=np.int64)-one,one)).tolist()


def witness(steps,xyz,mask,age0):
    if not mask.any():return None
    score=np.where(mask[...,None],abs(steps),-1)
    age,j,c=np.unravel_index(score.argmax(),score.shape)
    x,y,t=map(int,xyz[j])
    frame=t+int(age)+age0
    return dict(peak=int(score[age,j,c]),xy=[x,y],age=int(age)+age0+1,frame=frame,
                slot=frame%2,change=steps[age,j].tolist())


def movement(delta,ref,xyz,cadence=None):
    assert delta.shape==ref.shape==(5,len(xyz),3)
    slot=(np.arange(1,6)[:,None]+xyz[:,2])%2
    answer={}
    for code in MODES:
        d,r=(delta,ref) if code=="rgb" else (colour(delta),colour(ref))
        stable=(r==0).all(-1)
        peak=abs(d).max(-1)
        changed=stable&(peak>0)
        over=stable&(peak>1)
        answer[code]=dict(stable=totals(stable,slot),nonzero=totals(changed,slot),
                          over=totals(over,slot),worst=witness(d,xyz,stable,1))
        if cadence is not None:
            base=cadence if code=="rgb" else colour(cadence)
            previous=stable&(abs(base).max(-1)>1)
            added=over&~previous
            removed=previous&~over
            near=np.isin(xyz[:,:2]%16,(0,15)).any(1)
            answer[code]["vs_cadence"]=dict(
                added=totals(added,slot),removed=totals(removed,slot),
                near_added=totals(added&near,slot),near_stable=totals(stable&near,slot),
                rgb_one=totals(added&(abs(delta).max(-1)<=1),slot),
                first=witness(d,xyz,added,1))
    return answer


def spatial(xyz,pixels,axis):
    i,j=cs.neighbours(xyz,axis)
    k=0 if axis=="x" else 1
    assert np.all(xyz[j]-xyz[i]==np.eye(3,dtype=int)[k])
    phase=xyz[j,k]%16
    border=phase==0
    slot=(np.arange(6)[:,None]+xyz[i,2])%2
    masks=dict(seam=border,inside=~border)
    groups={key:dict(n=totals(np.broadcast_to(which,slot.shape),slot),models={}) for key,which in masks.items()}
    counts=np.bincount(phase,minlength=16)
    profiles={}
    for method,y in pixels.items():
        edges=cs.edge_values(y,i,j)
        u=y[:,:,j].astype(np.int32)-y[:,:,i].astype(np.int32)
        e=u[0]-u[1]
        assert np.array_equal((e*e).sum(-1),edges["error"])
        phase_energy=np.bincount(phase,weights=edges["error"].sum(0),minlength=16)
        profiles[method]=phase_energy.astype(np.int64).tolist()
        for tag,mask in masks.items():
            sums={key:totals(edges[f]*mask,slot) for key,f in
                  (("event","scene"),("bare","reference"),("residual","error"),("new","new"),("lost","lost"))}
            select=np.broadcast_to(mask,slot.shape)
            sums["worst"]=witness(e,xyz[i],select,0)
            sums["chroma"]=totals((colour(e)**2).sum(-1)*mask,slot)
            sums["over"]=totals((abs(e).max(-1)>1)&mask,slot)
            groups[tag]["models"][method]=sums
        if method=="cadence":base=e
        if method in ("reach","witness"):
            d=e-base
            for tag,mask in masks.items():
                groups[tag]["models"][method]["vs_cadence"]=dict(
                    energy=int(np.sum(d[:,mask]**2,dtype=np.int64)),
                    changed=int(np.any(d[:,mask]!=0,axis=-1).sum()),
                    worst=witness(d,xyz[i],np.broadcast_to(mask,slot.shape),0))
    return dict(pairs=len(i),phase=counts.tolist(),residual_sse=profiles,groups=groups)


def analyse(xyz,pixels):
    temporal={}
    for k in VIEWS:
        ref=np.diff(view(pixels["V3"],k),axis=0)
        base=np.diff(view(pixels["cadence"],k),axis=0)
        temporal[k]={n:movement(np.diff(view(y,k),axis=0),ref,xyz,
                                 base if n in ("reach","witness") else None) for n,y in pixels.items()}
    return dict(n=len(xyz),coordinates=wr.digest(xyz.astype("<i4").tobytes()),steps=temporal,
                edges={axis:spatial(xyz,pixels,axis) for axis in ("x","y")})


def count(table):
    return sum(map(sum,table))


def edge_rms(row,name,key="residual"):
    return (count(row["models"][name][key])/(count(row["n"])*(2 if key=="chroma" else 3)))**.5


def extremes(rows):
    out={}
    for method in NAMES:
        table=out[method]={}
        for view_name in VIEWS:
            for mode in MODES:
                values={k:v["steps"][view_name][method][mode] for k,v in rows.items()}
                def highest(record):return record["worst"]["peak"] if record["worst"] else -1
                key=max(values,key=lambda k:highest(values[k]))
                table[view_name+"_"+mode]=dict(case=key,at=values[key]["worst"],
                    **{m:sum(count(row[m]) for row in values.values()) for m in ("stable","nonzero","over")})
        axis_rows={k+"/"+a:g["groups"] for k,v in rows.items() for a,g in v["edges"].items()}
        def difference(r):return edge_rms(r["seam"],method)-edge_rms(r["inside"],method)
        key=max(axis_rows,key=lambda k:difference(axis_rows[k]))
        r=axis_rows[key]
        table["contrast"]=dict(case_axis=key,seam=edge_rms(r["seam"],method),
                               inside=edge_rms(r["inside"],method),delta=difference(r))
        key=max(axis_rows,key=lambda k:axis_rows[k]["seam"]["models"][method]["worst"]["peak"])
        table["peak"]=dict(case_axis=key,at=axis_rows[key]["seam"]["models"][method]["worst"])
    return out


def verify(d):
    docs=documents()
    assert d["pins"]==pins() and d["records"]==RECORDS and d["sha"]==traces(docs)
    rows=d["cases"]
    assert list(rows)==[n+"/"+k for n in wr.NETS for k in wr.CASES]
    for key,row in rows.items():
        case=key.split("/",1)[1]
        xyz=cs.old.coordinates(case)
        assert row["n"]==len(xyz) and row["coordinates"]==wr.digest(xyz.astype("<i4").tobytes())
        assert tuple(row["steps"])==VIEWS and tuple(row["edges"])==("x","y")
        for axis,edge in row["edges"].items():
            i,j=cs.neighbours(xyz,axis)
            phase=xyz[j,int(axis=="y")]%16
            assert len(i)==edge["pairs"] and edge["phase"]==np.bincount(phase,minlength=16).tolist()
            groups=edge["groups"]
            for k,m in (("seam",phase==0),("inside",phase!=0)):
                slot=(np.arange(6)[:,None]+xyz[i,2])%2
                assert groups[k]["n"]==totals(np.broadcast_to(m,slot.shape),slot)
                assert tuple(groups[k]["models"])==NAMES
                for name,r in groups[k]["models"].items():
                    profile=edge["residual_sse"][name]
                    assert count(r["residual"])==(profile[0] if k=="seam" else sum(profile[1:]))
                    assert 0<=r["worst"]["peak"]<=510
                    for metric in ("lost","new","over"):
                        v=np.array(r[metric])
                        assert (v>=0).all() and (v<=groups[k]["n"]).all()
        for stream,models in row["steps"].items():
            assert tuple(models)==NAMES
            for name,record in models.items():
                assert tuple(record)==MODES
                for code,r in record.items():
                    assert r["stable"]==models["V3"][code]["stable"]
                    a,b,c=[np.asarray(r[m]) for m in ("stable","nonzero","over")]
                    assert a.shape==b.shape==c.shape==(5,2)
                    assert (c>=0).all() and (c<=b).all() and (b<=a).all() and (a.sum(1)<=len(xyz)).all()
                    if name in ("reach","witness"):
                        z=r["vs_cadence"]
                        old=np.asarray(models["cadence"][code]["over"])
                        add,remove,near,base,small=[np.asarray(z[k]) for k in
                            ("added","removed","near_added","near_stable","rgb_one")]
                        assert np.array_equal(old+add-remove,c)
                        assert (near>=0).all() and (near<=add).all() and (add<=c).all()
                        assert (near<=base).all() and (base<=a).all()
                        assert (small>=0).all() and (small<=add).all()
                        assert (remove>=0).all() and (remove<=old).all()
                        assert bool(add.any())==(z["first"] is not None)
                    if name=="V3":assert not b.any()
                    if not a.any():assert r["worst"] is None
                    else:
                        p=r["worst"]["peak"]
                        assert (p>0)==bool(b.any()) and (p>1)==bool(c.any())
    assert d["worst"]==extremes(rows)
    return True


def run(paths):
    docs=documents()
    rows={}
    for net in wr.NETS:
        for label,xyz,pixels in checked(paths,docs,net):
            rows[label]=analyse(xyz,pixels)
            print(label,flush=True)
    return dict(pins=pins(),records=RECORDS,sha=traces(docs),cases=rows,worst=extremes(rows))


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    args=sys.argv[1:]
    if args:
        assert len(args)==6 and args[0] in ("--write","--check")
        data=run([Path(a) for a in args[1:]])
        assert verify(data)
        if args[0]=="--write":OUT.write_text(json.dumps(data,separators=(",",":"),allow_nan=False)+"\n")
        else:assert data==read("blockrisk25")
    assert verify(read("blockrisk25"))
