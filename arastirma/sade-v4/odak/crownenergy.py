"""20. seri. Durağan çıkış, değişmeyen çiftte güven ve eksiltilmiş çift karşılaştırması."""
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
import groveenergy as grove

e,np,prev,lock=grove.e,grove.np,grove.prev,grove.lock
D,STYLES=grove.D,grove.STYLES
COMMIT="d2490d88a6f2e2a8974b4b03fdf110912f3ef1c5"
NEW=("elm","cedar","pine","spruce")
PAIRS=(NEW[:2],NEW[2:])
EQUAL=PAIRS
TRAIN="crownfit"
NAMES=(*grove.NAMES,*NEW)
CHECK=(*grove.CHECK,*grove.NEW)
REPLAY=grove.NEW
OUT=e.E/"energy_crown.json"
PINS={
    "crownmodel.py":"c3075945de3d144c2bcb43599d28e67733245069cac154fd00a40846718d8e5c",
    "crownplan.py":"6ad327c630ec2a77ba22b63862982d4ac22717df81fe51872b61f0a1da4ae119",
    "crownfit.py":"dada3be4227bd6f50ef03fa856ee0e6d07b0131f35dae2377e4d061de3833e55",
    "crownshader.py":"e62d5fcb12b7b09940f17214dbc9ba26bbe1244877e33a729b5810494353dd1e",
    "crowntrain.py":"5ec666963dae3575af0d7ae5f8922d199fd8f64a150bee841decdb365e3c1dc6",
    "evidence/crownfit.json":"d7692cde53ad18c44cff0ccc1d068fbb5852d7e4df0ee943d4967d15aa944339",
    "evidence/energy_grove.json":"fbe826fbe754498e8e3f84e26f54726f9b3dc8ce9751b9af6c03811c867ff53a",
    "CROWN-PLAN.md":"36075bdd17cbbec56f949d0977814667419a280898e3dcd4beacf11e68240cdc",
    "test_crown.py":"11739d232d1069c958384b4a68660a3ef85774486521faea37cade6f46d86dc3",
    "groveenergy.py":"415a6867a10ee08d98360f0048d7d7e1bd8a1282310061614c1ecad14ff7c9e5",
    "test_groveenergy.py":"2acd8b53935809bfb84cde3f229a11200ef107bbf2a3ceb97082f28850c46dc4",
}


def frozen():
    if not (COMMIT and NEW and TRAIN):
        raise RuntimeError("Adaylar ve eğitim kaydı sabitlenmeden ölçüm yapılamaz")


def sources():
    frozen()
    hashes=grove.sources()
    for key,digest in (*PINS.items(),*e.read(TRAIN)["pins"].items()):
        assert e.mat.digest(D/key)==digest,key
        path=str((D/key).resolve().relative_to(e.ROOT))
        assert hashes.setdefault(path,digest)==digest,path
    for key in ("crownenergy.py","test_crownenergy.py"):
        hashes["odak/"+key]=e.mat.digest(D/key)
    return hashes


def compare_training(training,references):
    # stilde ölçü sırası eğitim kaydından bağımsız adlarla belirlenir.
    out={}
    for name,record in references.items():
        rows=record["scores"]
        d=out[name]=dict(source=record["source"],styles={})
        for style,scores in zip(STYLES,rows,strict=True):
            t=training["styles"][style]["methods"][name]
            delta={k:t[k]-v for k,v in zip(("N1","X","Q","N3"),scores,strict=True)}
            assert max(map(abs,delta.values()))<1.e-9,(style,name,delta)
            d["styles"][style]=delta
    return out


def training_delta(training,fit,select=None):
    assert fit["phase"]==0 and fit["tiles"]==96
    assert fit["columns"]==["N1","X","Q","N3"]
    if select is None:
        frozen()
        import crownplan
        assert tuple(crownplan.PLAN)==NEW
        select=crownplan.SELECT
        assert select==dict(elm="peak/7.46",cedar="peak/7.46",pine="peak/7.38",spruce="peak/7.38")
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
        assert len(rec["weights"])==21 and min(rec["weights"][16:])>=0.
        assert all(w*8192.==round(w*8192.)for w in rec["weights"])
        m=data["fit"]["all"]["methods"][n]
        assert m["N1"]<=float(key.split("/")[-1]) and m["X"]>=14.03 and m["Q"]>=1.94
        rows=[g for g in data["groups"] if g["phase"]==0]
        for style,g,diag in zip(STYLES,rows,rec["diag"],strict=True):
            assert g["style"]==style
            for k in ("light","colour"):
                assert abs(g["crown_parts"][n][k]-diag[k])<1.e-9
    return delta


def difference(images,full,pairs,equal):
    out={}
    for a,b in pairs:
        d=out[b]=lock.static_delta(images[b],images[a])
        if full and (a,b) in equal:assert d["bits_differ"]==0,(a,b)
        d["colour"]=e.s.rms(255.*e.s.chroma(images[b]-images[a]))
        d["changed8"]=int(np.any(np.rint(images[b]*255.)!=np.rint(images[a]*255.),axis=-1).sum())
    return out


def error_parts(y,target):
    err=255.*(y-target)
    common=err.mean(-1,keepdims=True)
    return dict(light=float(np.mean(common**2)),colour=float(np.mean((err-common)**2)))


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
    return reduce_pairs([dict(g,grove_pairs=g["crown_pairs"])for g in groups],fit)


SURFACE=("fresh_0","fresh_1","fake_0","fake_1")


def surface_cases(candidate,rgb):
    for c in SURFACE:
        slot=int(c[-1])
        fresh=c.startswith("fresh")
        live=rgb if fresh else prev.fake(rgb,slot)
        yield c,candidate(*live,slot=slot,gap=0. if fresh else .5,
                          age=1. if fresh else .5,past=None,usable=False,change=-1.)


def surface_reference(g,c):
    return g["scores"] if c.startswith("fresh") else g["damaged_tiles"][int(c[-1])]


def surface(candidate,rgb,targets,g):
    # Bu ek ölçüm eski beş koşulu ve kapsamlarını değiştirmiyor.
    result={}
    for c,images in surface_cases(candidate,rgb):
        ref=surface_reference(g,c)
        pairs=result[c]=pair_delta(images,False)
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
            rows=[g["crown_surface"][c][b]for g in sub]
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
    def evaluated(*args,**kwargs):
        # Hedef yalnız aday döndükten sonra görülür.
        outputs=candidate(*args,**kwargs)
        if not kwargs:
            parts.update({n:error_parts(y,targets["N3"])for n,y in outputs.items()})
        return outputs
    group=measure(rgb,targets,ref,old,control,evaluated)
    # Yeni eşleştirmeler önceki Grove verisinin üzerine yazılmaz.
    group["crown_pairs"]=group["grove_pairs"]
    group["grove_pairs"]=old["grove_pairs"]
    group["crown_parts"]=parts
    group["crown_surface"]=surface(candidate,rgb,targets,group)
    return group


def pooled_parts(groups,fit):
    cells=[g for g in groups if (g["phase"]==0)==fit]
    return {n:{k:float(np.mean([g["crown_parts"][n][k]for g in cells]))
               for k in ("light","colour")}for n in NEW}


def verify(data,old):
    assert data["sha256"]==sources() and old==e.read("energy_grove")
    assert data["methods"]==list(NAMES) and data["commit"]==COMMIT and data["phase"]=="crown"
    for k,v in old.items():
        if k not in ("phase","commit","sha256","methods","groups","fit","test"):assert data[k]==v
    assert data["crown_fit_delta"]==check_fit(data)
    assert len(data["groups"])==12
    for g,before in zip(data["groups"],old["groups"],strict=True):
        for k,v in before.items():
            if k not in ("scores","support","damaged_tiles"):assert g[k]==v
        assert tuple(g["scores"])==(*before["scores"],*NEW)
        assert all(g["scores"][k]==v for k,v in before["scores"].items())
        assert tuple(g["support"])==prev.CONDITIONS and set(g["crown_pairs"])==set(prev.CONDITIONS)
        assert len(g["damaged_tiles"])==2
        assert tuple(g["crown_surface"])==SURFACE
        for c,rows in g["crown_surface"].items():
            assert tuple(rows)==tuple(b for a,b in PAIRS)
            for a,b in PAIRS:
                d=rows[b]
                assert 0<=d["bits_differ"]<=32*108**2*3 and 0<=d["changed8"]<=32*108**2
                assert 0.<=d["rms"]<=d["max_codes"]+1.e-10<=255.+1.e-10 and 0.<=d["colour"]<=510.
                assert tuple(d["scores"])==e.FIELDS
                for v in d["scores"].values():
                    assert len(v)==32 and np.isfinite(v).all() and 0.<=min(v)<=max(v)<=255.
        for slot,rows in enumerate(g["damaged_tiles"]):
            assert tuple(rows)==(*CHECK,*NEW)
            assert all(rows[k]==v for k,v in before["damaged_tiles"][slot].items())
        for c,rows in g["support"].items():
            assert tuple(rows)==(*CHECK,*NEW)
            assert all(rows[k]==v for k,v in before["support"][c].items())
            assert tuple(g["crown_pairs"][c])==tuple(b for a,b in PAIRS)
            for a,b in PAIRS:
                d=g["crown_pairs"][c][b]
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
                    t=g["crown_parts"][n]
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
        assert data["paired_crown"][part]==paired(data["groups"],fit)
        assert data["parts_crown"][part]==pooled_parts(data["groups"],fit)
        assert data["surface_crown"][part]==surface_summary(data["groups"],fit)
        for c,rows in data["surface_crown"][part].items():
            mode="full" if c.startswith("fresh") else c
            for a,b in PAIRS:
                ref=data[part]["all"]["comparison"][a][mode]
                assert all(abs(ref[k]-v)<1.e-10 for k,v in rows[b]["baseline"].items())
        for n in NEW:
            r=data[part]["all"]["comparison"][n]
            assert abs(sum(data["parts_crown"][part][n].values())-r["full"]["N3"]**2)<1.e-9
            print(part,n,*[f"{k}={r['full'][k]:.6f}" for k in e.FIELDS],
                  *[f"{c}={r[c]['shift']:.6f}" for c in prev.CONDITIONS[1:]])


def run(folder,old):
    hashes=sources()
    import crownmodel
    import grovemodel
    data=dict(old,groups=[],commit=COMMIT,methods=list(NAMES),phase="crown",sha256=hashes)
    for style in STYLES:
        x,p,q,one,three=e.s.st.read(folder,style)
        def v3(rgb):
            a,b,c=rgb
            return c+e.s.st.boost(a,b,c)
        refs=[v3((x,p,q))]+[v3(prev.fake((x,p,q),i))for i in (0,1)]
        for b in old["groups"]:
            if b["style"]!=style:continue
            a,u,v,n1,n3,*ref=[e.s.sub(z,b["phase"]) for z in (x,p,q,one,three,*refs)]
            row=observe((a,u,v),dict(X=a,Q=v,N3=n3,N1=n1),ref,b,grovemodel.pic,crownmodel.pic)
            data["groups"].append(row)
            print(style,b["phase"],len(b["ids"]),flush=True)
    for k in ("fit","test"):
        data[k]=split(data["groups"],old[k],k=="fit",data["relative"])
    data["paired_crown"]={k:paired(data["groups"],k=="fit")for k in ("fit","test")}
    data["parts_crown"]={k:pooled_parts(data["groups"],k=="fit")for k in ("fit","test")}
    data["surface_crown"]={k:surface_summary(data["groups"],k=="fit")for k in ("fit","test")}
    data["crown_fit_delta"]=check_fit(data)
    verify(data,old)
    OUT.write_text(json.dumps(data,allow_nan=False,separators=(",",":"))+"\n")


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    frozen()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path,nargs="?")
    args=parser.parse_args()
    old=e.read("energy_grove")
    grove.verify(old,e.read("energy_lock"))
    if args.data:run(args.data,old)
    else:verify(e.read("energy_crown"),old)
