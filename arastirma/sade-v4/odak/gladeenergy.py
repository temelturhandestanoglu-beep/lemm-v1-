"""21. seri. Durağan çıkış, değişmeyen çiftte güven ve eksiltilmiş çift karşılaştırması."""
import argparse
import json
import os
from pathlib import Path
import sys
from types import FunctionType,SimpleNamespace

sys.dont_write_bytecode=True
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[k]="1"
import crownenergy as crown

grove=crown.grove

e,np,prev,lock=grove.e,grove.np,grove.prev,grove.lock
D,STYLES=grove.D,grove.STYLES
COMMIT="18f257f91fceb6e371bd62f0e2a0c4ed00ce531b"
NEW=("ash","birch","beech","maple")
PAIRS=(NEW[:2],NEW[2:])
EQUAL=PAIRS
TRAIN="gladepair"
CHOICE=dict(ash="joint/7.46",birch="joint/7.46",beech="balance/7.43",maple="balance/7.43")
NAMES=(*crown.NAMES,*NEW)
CHECK=(*crown.CHECK,*crown.NEW)
REPLAY=crown.NEW
OUT=e.E/"energy_glade.json"
PINS={
    "glademodel.py":"65c872bcd9c8838a1117e1946adf9da994bef23cfb0763e070fe67cf074c9c42",
    "gladeplan.py":"c43b61acee4808316240cbb837a24d7c6d5118035ea6e1f6357402aee2376d4d",
    "gladefit.py":"ad0cb3cdfb8f6a9a54405fb1098a805088240c5540833a573df92e80b6e3376c",
    "gladepair.py":"24fc362c8f1aae912a4c1372775c7b15d78f578e648763c7f5f4473df1938c75",
    "evidence/gladepair.json":"b8bcd65189b91d7234e52b610067b9f2ba0c45d09bb0910878597d24c08471af",
    "gladeshader.py":"81eb45277c0814f43e69ab3a42a36eb87d39ac7f2da37b49a7a2a67536293625",
    "gladetrain.py":"34821ed1ce0bda399623984a89dca7ad108f0360db8560f520a1c1eedb4c6804",
    "evidence/gladefit.json":"9046ca2ef071e64264121f8e72545667b5094c342e4aa1d15aaf2033a7354e4e",
    "evidence/energy_crown.json":"00270776f0483abdf72e77f44110179ddad6419a5d56d2e43d088dd9d89b3e5c",
    "GLADE-PLAN.md":"d739a2df70b95ac40987d0b843dce6d2412d717163448feca570385b86afd153",
    "test_glade.py":"29856aec3cc780961b16de652a114ed6aee5ea27e769cbac3092f55b38127bc2",
    "crownenergy.py":"477ee21a1b305bfbca61024bee376f8b4ca3e0f53dd9de278df60d848c340445",
    "test_crownenergy.py":"1d16639427c5f84a130184b4e2aa797a677645d92677d0cc6244170a6b9b1dc8",
}


def frozen():
    if not (COMMIT and NEW and TRAIN):
        raise RuntimeError("Adaylar ve eğitim kaydı sabitlenmeden ölçüm yapılamaz")


def sources():
    frozen()
    hashes=crown.sources()
    for key,digest in (*PINS.items(),*e.read(TRAIN)["pins"].items()):
        assert e.mat.digest(D/key)==digest,key
        path=str((D/key).resolve().relative_to(e.ROOT))
        assert hashes.setdefault(path,digest)==digest,path
    for key in ("gladeenergy.py","test_gladeenergy.py"):
        hashes["odak/"+key]=e.mat.digest(D/key)
    return hashes


compare_training=crown.compare_training
difference=crown.difference
error_parts=crown.error_parts


def training_delta(training,fit,select=None):
    assert fit["phase"]==0 and fit["tiles"]==96
    assert fit.get("columns",["N1","X","Q","N3"])==["N1","X","Q","N3"]
    if select is None:
        frozen()
        import gladeplan
        assert tuple(gladeplan.PLAN)==NEW
        select=gladeplan.SELECT
        assert select==CHOICE

    assert set(select)==set(NEW)
    references={}
    for n in NEW:
        key=select[n]
        r=fit["experiments"][key]["history"][-1]
        assert r["passed"]
        references[n]=dict(source=key,scores=r["measures"]["projected"])
    for a,b in PAIRS:
        assert references[a]==references[b]
    return compare_training(training,references)


def check_fit(data):
    fit=e.read(TRAIN)
    delta=training_delta(data["fit"],fit)
    for n,r in delta.items():
        key=r["source"]
        rec=fit["experiments"][key]["history"][-1]
        assert len(rec["weights"])=={"joint/7.46":20,"balance/7.43":22}[key]
        assert all(w*8192.==round(w*8192.)for w in rec["weights"])
        m=data["fit"]["all"]["methods"][n]
        assert m["N1"]<=float(key.split("/")[-1]) and m["X"]>=14.03 and m["Q"]>=1.94
        rows=[g for g in data["groups"] if g["phase"]==0]
        for style,g,diag in zip(STYLES,rows,rec["diag"],strict=True):
            assert g["style"]==style
            t=g["glade_colour"][n]
            assert t["exact"]==diag["exact"]
            assert [t["lost_exact"],t["stored_lost"]]==diag["lost"]
            assert [t["lower"],t["stored_lower"]]==diag["lower"]
    return delta


ANGLE=("V3","elm","pine",*NEW)


def angle(y,q,n3):
    # Kısa yay atan2 ile, açı tanımsızsa gözlem yalnız uzunluk sayacında kalır.
    def axis(z):
        a,b=255.*(z[...,0]-z[...,1]),255.*(z[...,2]-z[...,1])
        return a,b,np.hypot(a,b)
    u,v,h=axis(n3)
    def side(z):
        a,b,k=axis(z)
        return k,np.degrees(np.arctan2(abs(a*v-b*u),a*u+b*v))
    l,old=side(q)
    m,new=side(y)
    bigger=m>l+1.e-9
    valid=(l>1.e-9)&(m>1.e-9)&(h>1.e-9)
    change=new-old
    def counts(mask):
        both=mask&valid&bigger
        return dict(pixels=int(mask.sum()),valid=int((mask&valid).sum()),
                    higher=int((mask&bigger).sum()),eligible=int(both.sum()),
                    worse=int((both&(change>1.e-8)).sum()),
                    over1=int((both&(change>1.)).sum()),
                    better=int((both&(change< -1.e-8)).sum()))
    return dict(all=counts(np.ones_like(valid)),exact=counts(np.all(q==n3,axis=-1)))


def colour(y,q,n3):
    exact=np.all(q==n3,axis=-1)
    def norm(x):return np.hypot(x[...,0]-x[...,1],x[...,2]-x[...,1])*255.
    old=norm(q)
    def result(x):
        reduced=norm(x)<old-1.e-9
        return int(reduced.sum()),int((reduced&exact).sum())
    stored=np.rint(y.astype(np.float16).astype(float)*255.)/255.
    a,b=result(y)
    c,d=result(stored)
    return dict(exact=int(exact.sum()),lower=a,lost_exact=b,stored_lower=c,stored_lost=d)


def pair_delta(images,full):
    assert tuple(images)==NEW
    return difference(images,full,PAIRS,EQUAL)


# Yöntem listeleri yalnız bu işlev kopyalarında genişletilir.
aggregate=FunctionType(e.aggregate.__code__,{**vars(e),"NAMES":NAMES})
context=dict(vars(lock),NEW=NEW,aggregate=aggregate,prev=SimpleNamespace(**dict(vars(prev),CHECK=CHECK)))
context["table"]=FunctionType(lock.table.__code__,context)
split=FunctionType(lock.split.__code__,context)
measure=FunctionType(grove.observe.__code__,dict(vars(grove),NEW=NEW,REPLAY=REPLAY,pair_delta=pair_delta))
reduce_pairs=FunctionType(grove.paired.__code__,dict(vars(grove),PAIRS=PAIRS))


def paired(groups,fit):
    return reduce_pairs([dict(g,grove_pairs=g["glade_pairs"])for g in groups],fit)


SURFACE=("valid_0","valid_1","fresh_0","fresh_1","fake_0","fake_1")


def surface_cases(candidate,rgb):
    for c in SURFACE:
        slot=int(c[-1])
        fresh=not c.startswith("fake")
        live=rgb if fresh else prev.fake(rgb,slot)
        valid=c.startswith("valid")
        past=(rgb[2]-rgb[1] if slot else rgb[1]-rgb[0])if valid else None
        yield c,candidate(*live,slot=slot,gap=0. if fresh else .5,
                          age=1. if fresh else .5,past=past,usable=valid,change=-1.)


def surface_reference(g,c):
    return g["scores"] if not c.startswith("fake") else g["damaged_tiles"][int(c[-1])]


def surface(candidate,rgb,targets,g):
    # Bu ek ölçüm eski beş koşulu ve kapsamlarını değiştirmiyor.
    result={}
    for c,images in surface_cases(candidate,rgb):
        ref=surface_reference(g,c)
        pairs=result[c]=pair_delta(images,c.startswith("valid"))
        for a,b in PAIRS:
            original=e.rms_by_tile(images[a],targets)
            assert all(v==ref[a][k] for k,v in original.items()),(c,a)
            assert np.min(images[b])>=0. and np.max(images[b])<=1.
            pairs[b]["scores"]=e.rms_by_tile(images[b],targets)
    return result


def surface_summary(groups,fit):
    sub=[g for g in groups if (g["phase"]==0)==fit]
    out={}
    for c in SURFACE:
        o=out[c]={}
        for a,b in PAIRS:
            rows=[g["glade_surface"][c][b]for g in sub]
            original=[surface_reference(g,c)[a]for g in sub]
            rs=o[b]=dict(against=a,changed8=sum(v["changed8"]for v in rows),
                         bits_differ=sum(v["bits_differ"]for v in rows),
                         max_codes=max(v["max_codes"]for v in rows))
            for k in ("rms","colour"):
                rs[k]=e.s.rms(np.array([v[k]for v in rows]))
            def collect(table):
                return {k:np.asarray([v[k]for v in table]).ravel() for k in e.FIELDS}
            base=collect(original)
            alt=collect([v["scores"]for v in rows])
            rs["baseline"]={k:e.s.rms(v)for k,v in base.items()}
            rs["output"]={k:e.s.rms(v)for k,v in alt.items()}
            rs["vs"]=prev.prior.paired(alt,base)
    return out


def observe(rgb,targets,ref,old,control,candidate):
    parts={}
    colours={}
    angles={"V3":angle(ref[0],rgb[2],targets["N3"])}
    def replay(*args,**kwargs):
        outputs=control(*args,**kwargs)
        if not kwargs:
            for n in ("elm","pine"):angles[n]=angle(outputs[n],rgb[2],targets["N3"])
        return outputs
    def evaluated(*args,**kwargs):
        # Hedef yalnız aday döndükten sonra görülür.
        outputs=candidate(*args,**kwargs)
        if not kwargs:
            angles.update({n:angle(y,rgb[2],targets["N3"])for n,y in outputs.items()})
            colours.update({n:colour(y,rgb[2],targets["N3"])for n,y in outputs.items()})
            parts.update({n:error_parts(y,targets["N3"])for n,y in outputs.items()})
        return outputs
    group=measure(rgb,targets,ref,old,replay,evaluated)
    group["glade_angle"]=angles
    # Yeni eşleştirmeler önceki Grove verisinin üzerine yazılmaz.
    group["glade_pairs"]=group["grove_pairs"]
    group["grove_pairs"]=old["grove_pairs"]
    group["glade_parts"]=parts
    group["glade_colour"]=colours
    group["glade_surface"]=surface(candidate,rgb,targets,group)
    return group


def pooled_parts(groups,fit):
    cells=[g for g in groups if (g["phase"]==0)==fit]
    return {n:{k:float(np.mean([g["glade_parts"][n][k]for g in cells]))
               for k in ("light","colour")}for n in NEW}


def pooled_colour(groups,fit):
    cells=[g for g in groups if (g["phase"]==0)==fit]
    return {n:{k:sum(g["glade_colour"][n][k]for g in cells)
               for k in cells[0]["glade_colour"][n]}for n in NEW}


def pooled_angle(groups,fit):
    cells=[g["glade_angle"]for g in groups if (g["phase"]==0)==fit]
    return {n:{c:{k:sum(z[n][c][k]for z in cells)for k in cells[0][n][c]}
               for c in ("all","exact")}for n in ANGLE}


def verify(data,old):
    assert data["sha256"]==sources() and old==e.read("energy_crown")
    assert data["methods"]==list(NAMES) and data["commit"]==COMMIT and data["phase"]=="glade"
    for k,v in old.items():
        if k not in ("phase","commit","sha256","methods","groups","fit","test"):assert data[k]==v
    assert data["glade_fit_delta"]==check_fit(data)
    assert len(data["groups"])==12
    for g,before in zip(data["groups"],old["groups"],strict=True):
        for k,v in before.items():
            if k not in ("scores","support","damaged_tiles"):assert g[k]==v
        assert tuple(g["scores"])==(*before["scores"],*NEW)
        assert all(g["scores"][k]==v for k,v in before["scores"].items())
        assert tuple(g["support"])==prev.CONDITIONS and set(g["glade_pairs"])==set(prev.CONDITIONS)
        assert len(g["damaged_tiles"])==2
        assert tuple(g["glade_surface"])==SURFACE
        assert tuple(g["glade_colour"])==NEW
        assert tuple(g["glade_angle"])==ANGLE
        for name,entry in g["glade_angle"].items():
            assert entry["exact"]["pixels"]==g["glade_colour"]["ash"]["exact"]
            assert entry["all"]["pixels"]==32*108**2
            assert entry["exact"]["better"]==0
            for z in entry.values():
                assert 0<=z["over1"]<=z["worse"]<=z["eligible"]<=z["higher"]<=z["pixels"]
                assert 0<=z["better"]+z["worse"]<=z["eligible"]<=z["valid"]<=z["pixels"]
            assert all(v<=entry["all"][k]for k,v in entry["exact"].items())
        for a,b in PAIRS:
            t=g["glade_colour"][a]
            assert t==g["glade_colour"][b] and g["glade_angle"][a]==g["glade_angle"][b]
            assert 0<=t["lost_exact"]<=t["exact"]<=32*108**2 and 0<=t["stored_lost"]<=t["exact"]
            assert t["lost_exact"]<=t["lower"]<=32*108**2 and t["stored_lost"]<=t["stored_lower"]<=32*108**2
        for c,rows in g["glade_surface"].items():
            assert tuple(rows)==tuple(b for a,b in PAIRS)
            for a,b in PAIRS:
                d=rows[b]
                assert 0<=d["bits_differ"]<=32*108**2*3 and 0<=d["changed8"]<=32*108**2
                assert 0.<=d["rms"]<=d["max_codes"]+1.e-10<=255.+1.e-10 and 0.<=d["colour"]<=510.
                if c.startswith("valid"):
                    assert all(v==0 for k,v in d.items() if k!="scores")
                    assert d["scores"]==g["scores"][a]
                assert tuple(d["scores"])==e.FIELDS
                for v in d["scores"].values():
                    assert len(v)==32 and np.isfinite(v).all() and 0.<=min(v)<=max(v)<=255.
        for slot,rows in enumerate(g["damaged_tiles"]):
            assert tuple(rows)==(*CHECK,*NEW)
            assert all(rows[k]==v for k,v in before["damaged_tiles"][slot].items())
        for c,rows in g["support"].items():
            assert tuple(rows)==(*CHECK,*NEW)
            assert all(rows[k]==v for k,v in before["support"][c].items())
            assert tuple(g["glade_pairs"][c])==tuple(b for a,b in PAIRS)
            for a,b in PAIRS:
                d=g["glade_pairs"][c][b]
                assert 0<=d["bits_differ"]<=32*108**2*3 and 0<=d["changed8"]<=32*108**2
                assert 0.<=d["rms"]<=d["max_codes"]+1.e-10<=255.+1.e-10 and 0.<=d["colour"]<=510.
                if c=="full" and (a,b) in EQUAL:
                    assert not any(d.values()) and rows[a]==rows[b] and g["scores"][a]==g["scores"][b]
            for n in NEW:
                r=rows[n]
                assert np.isfinite(list(r.values())).all() and min(r.values())>=0.
                assert r["changed8"]<=32*108**2
                if c.startswith("fake"):
                    src=g["damaged_tiles"][int(c[-1])][n]
                    fields=(*e.FIELDS,"shift")
                else:
                    assert abs(r["P"]-r["live_P"])<1.e-10 and abs(r["Q"]-r["live_Q"])<1.e-10
                    if c!="full":continue
                    assert r["shift"]==r["changed8"]==0
                    t=g["glade_parts"][n]
                    assert min(t.values())>=0. and abs(t["light"]+t["colour"]-r["N3"]**2)<1.e-9
                    src=g["scores"][n]
                    fields=e.FIELDS
                assert tuple(src)==fields
                for k in fields:
                    v=np.asarray(src[k])
                    assert v.shape==(32,) and v.min()>=0. and abs(e.s.rms(v)-r[k])<1.e-10
    for part in ("fit","test"):
        fit=part=="fit"
        assert data[part]==split(data["groups"],old[part],fit,data["relative"])
        assert data["paired_glade"][part]==paired(data["groups"],fit)
        assert data["parts_glade"][part]==pooled_parts(data["groups"],fit)
        assert data["colour_glade"][part]==pooled_colour(data["groups"],fit)
        assert data["angle_glade"][part]==pooled_angle(data["groups"],fit)
        assert data["surface_glade"][part]==surface_summary(data["groups"],fit)
        for c,rows in data["surface_glade"][part].items():
            mode="full" if not c.startswith("fake") else c
            for a,b in PAIRS:
                ref=data[part]["all"]["comparison"][a][mode]
                assert all(abs(ref[k]-v)<1.e-10 for k,v in rows[b]["baseline"].items())
        for n in NEW:
            r=data[part]["all"]["comparison"][n]
            assert abs(sum(data["parts_glade"][part][n].values())-r["full"]["N3"]**2)<1.e-9
            print(part,n,*[f"{k}={r['full'][k]:.6f}" for k in e.FIELDS],
                  *[f"{c}={r[c]['shift']:.6f}" for c in prev.CONDITIONS[1:]])


def training_group(g):
    # Eğitim sütunları ve renk sayacının stil sırası daha ilk grupta denetlenir.
    import gladeplan
    fit=e.read(TRAIN)
    index=STYLES.index(g["style"])
    for n in NEW:
        key=gladeplan.SELECT[n]
        result=fit["experiments"][key]["history"][-1]
        t=g["support"]["full"][n]
        metrics=[t[k]for k in ("N1","X","Q","N3")]
        np.testing.assert_allclose(metrics,result["measures"]["projected"][index],atol=1.e-9,rtol=0.)
        rec=g["glade_colour"][n]
        obs=result["diag"][index]
        assert [rec["lost_exact"],rec["stored_lost"]]==obs["lost"],(n,rec,obs)
        assert [rec["lower"],rec["stored_lower"]]==obs["lower"],(n,rec,obs)


def run(folder,old):
    hashes=sources()
    import glademodel
    import crownmodel
    data=dict(old,groups=[],commit=COMMIT,methods=list(NAMES),phase="glade",sha256=hashes)
    for style in STYLES:
        x,p,q,one,three=e.s.st.read(folder,style)
        def v3(rgb):
            a,b,c=rgb
            return c+e.s.st.boost(a,b,c)
        refs=[v3((x,p,q))]+[v3(prev.fake((x,p,q),i))for i in (0,1)]
        for b in old["groups"]:
            if b["style"]!=style:continue
            a,u,v,n1,n3,*ref=[e.s.sub(z,b["phase"]) for z in (x,p,q,one,three,*refs)]
            row=observe((a,u,v),dict(X=a,Q=v,N3=n3,N1=n1),ref,b,crownmodel.pic,glademodel.pic)
            if b["phase"]==0:training_group(row)
            data["groups"].append(row)
            print(style,b["phase"],len(b["ids"]),flush=True)
    for k in ("fit","test"):
        data[k]=split(data["groups"],old[k],k=="fit",data["relative"])
    data["paired_glade"]={k:paired(data["groups"],k=="fit")for k in ("fit","test")}
    data["parts_glade"]={k:pooled_parts(data["groups"],k=="fit")for k in ("fit","test")}
    data["surface_glade"]={k:surface_summary(data["groups"],k=="fit")for k in ("fit","test")}
    data["colour_glade"]={k:pooled_colour(data["groups"],k=="fit")for k in ("fit","test")}
    data["angle_glade"]={k:pooled_angle(data["groups"],k=="fit")for k in ("fit","test")}
    data["glade_fit_delta"]=check_fit(data)
    verify(data,old)
    OUT.write_text(json.dumps(data,allow_nan=False,separators=(",",":"))+"\n")


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    frozen()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path,nargs="?")
    args=parser.parse_args()
    old=e.read("energy_crown")
    crown.verify(old,e.read("energy_grove"))
    if args.data:run(args.data,old)
    else:verify(e.read("energy_glade"),old)
