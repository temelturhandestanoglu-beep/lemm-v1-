"""22. seri. Durağan çıkış, değişmeyen çiftte güven ve eksiltilmiş çift karşılaştırması."""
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
import gladeenergy as glade

grove=glade.grove

e,np,prev,lock=grove.e,grove.np,grove.prev,grove.lock
D,STYLES=grove.D,grove.STYLES
COMMIT="634448d3a288c0a9c5d1eaf28a2e0c775087aaaa"
NEW=("hazel","holly","aspen","rowan")
PAIRS=(NEW[:2],NEW[2:])
EQUAL=PAIRS
TRAIN={"short":("boughfit","slope/12","scores"),"broad":("branchfit","broad","measures")}
CHOICE=dict(hazel="short",holly="short",aspen="broad",rowan="broad")
NAMES=(*glade.NAMES,*NEW)
CHECK=(*glade.CHECK,*glade.NEW)
REPLAY=glade.NEW
OUT=e.E/"energy_bough.json"
PINS={
    "boughmodel.py": "95e8a91e7c0f4bb82eed4105a4eeaded5b9186016e0cb1a64ae8a1218a09cbc9",
    "boughplan.py": "920692123aef0b779999bc8242ef217505d9e15f0e5aedb4c78dd2c882e07fc1",
    "boughshader.py": "fddf5a04fb8f9a2bc6e1184f19c850ed9489ff59495b0a0ca7e664183794d697",
    "boughfit.py": "f02104a9b4d8a4a2978a8e5067fb7f9f4232f53410c8e6a791901c21abae9a68",
    "test_boughfit.py": "36674149c2e11f9c59a088bc1a9afc586da25b3eacddcc167ed50d1939d04505",
    "test_boughmodel.py": "c53b5813cf1dd5a4b16f8d64c36737bf2874b6537de75570bb5e336a183e14da",
    "branchfit.py": "7204c6437abf938db49c8b8b264cf5a6fff1480865a43317e3b1501ade95bbc9",
    "test_branchfit.py": "29d222650a633253ac4060eeb310f498ef33020a5486908e0f3448a8a4829007",
    "gladeenergy.py": "a6f99cb8a2b29987bec05359056904174c5e45d3bbc378a7dad587a6adceb347",
    "test_gladeenergy.py": "d0e2c9476f73373f15814f13ea38b5ab4857f8b6de863b4c1f3b4503061ae69e",
    "evidence/energy_glade.json": "6d6b7b1bcbb1347bee8bdedd61b1039f35732f5b809a9621904b41122270ae6c",
    "evidence/branchfit.json": "081cc4f369f2b1e1f5ef24c333e528350a3de2b1732a31e6160e5fac6d884166",
    "evidence/boughfit.json": "ba5c25e4bed93d257f5bc0ec9d40ed24c249bd3ca4c3d4ea5bba1c5ec7d5013d",
    "BOUGH-PLAN.md": "081ae18187e5a68c0661d45b6c172ee1cd3a6b8dde2120ded443b12a634d4c87",
    "arborstep.py": "7ccf1e21e7eddb0f84064c162e934ae020862d55a26e5edce8f407d46e01ba62",
    "bandbasis.py": "65bd020440e4d083f20b0949209f15932a2d72dbeb2c8074c09f65f9645d049d"
}


def frozen():
    if not (len(COMMIT)==40 and PINS and NEW and TRAIN):
        raise RuntimeError("Adaylar ve eğitim kaydı sabitlenmeden ölçüm yapılamaz")


def sources():
    frozen()
    hashes=glade.sources()
    inputs=[pair for source,_,_ in TRAIN.values()for pair in e.read(source)["pins"].items()]
    for key,digest in (*PINS.items(),*inputs):
        assert e.mat.digest(D/key)==digest,key
        path=str((D/key).resolve().relative_to(e.ROOT))
        assert hashes.setdefault(path,digest)==digest,path
    for key in ("boughenergy.py","test_boughenergy.py"):
        hashes["odak/"+key]=e.mat.digest(D/key)
    return hashes


compare_training=glade.compare_training
difference=glade.difference
error_parts=glade.error_parts


def records():
    frozen()
    import boughplan
    assert boughplan.SELECT==CHOICE and tuple(boughplan.PLAN)==NEW and boughplan.PAIRS==PAIRS
    out={}
    for key,(source,label,field) in TRAIN.items():
        doc=e.read(source)
        assert doc["phase"]==0 and doc["tiles"]==96
        if key=="broad":
            assert doc["freeze"]["selected"]==label
            assert doc["styles"]==list(STYLES)
        t=doc["trials"][label][-1]
        w=t["weights"]
        assert t["passed"] and w==boughplan.W[key] and len(w)=={"short":18,"broad":28}[key]
        assert all(k*8192.==round(k*8192.)for k in w) and 0.<=min(w[-6:])<=max(w[-6:])<=1.
        out[key]=dict(source=source+"/"+label,scores=t[field]["projected"],loss=t.get("loss"))
    return out


def training_delta(training,fit):
    assert set(fit)==set(TRAIN)
    references={n:fit[CHOICE[n]] for n in NEW}
    for a,b in PAIRS:assert references[a]==references[b]
    return compare_training(training,references)


def check_fit(data):
    fit=records()
    delta=training_delta(data["fit"],fit)
    for n in NEW:
        m=data["fit"]["all"]["methods"][n]
        assert m["N1"]<=7.46 and m["X"]>=14.03 and m["Q"]>=1.94
    rows=[g for g in data["groups"] if g["phase"]==0]
    for style,g in zip(STYLES,rows,strict=True):
        assert g["style"]==style
        training_group(g,fit)
    return delta


ANGLE=("V3","ash","beech",*NEW)


angle=glade.angle
colour=glade.colour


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
    return reduce_pairs([dict(g,grove_pairs=g["bough_pairs"])for g in groups],fit)


SURFACE=glade.SURFACE
surface_cases=glade.surface_cases
surface_reference=glade.surface_reference
surface=FunctionType(glade.surface.__code__,globals())


def surface_summary(groups,fit):
    sub=[g for g in groups if (g["phase"]==0)==fit]
    out={}
    for c in SURFACE:
        o=out[c]={}
        for a,b in PAIRS:
            rows=[g["bough_surface"][c][b]for g in sub]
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
            for n in ("ash","beech"):angles[n]=angle(outputs[n],rgb[2],targets["N3"])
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
    group["bough_angle"]=angles
    # Yeni eşleştirmeler önceki Grove verisinin üzerine yazılmaz.
    group["bough_pairs"]=group["grove_pairs"]
    group["grove_pairs"]=old["grove_pairs"]
    group["bough_parts"]=parts
    group["bough_colour"]=colours
    group["bough_surface"]=surface(candidate,rgb,targets,group)
    return group


def pooled_parts(groups,fit):
    cells=[g for g in groups if (g["phase"]==0)==fit]
    return {n:{k:float(np.mean([g["bough_parts"][n][k]for g in cells]))
               for k in ("light","colour")}for n in NEW}


def pooled_colour(groups,fit):
    cells=[g for g in groups if (g["phase"]==0)==fit]
    return {n:{k:sum(g["bough_colour"][n][k]for g in cells)
               for k in cells[0]["bough_colour"][n]}for n in NEW}


def pooled_angle(groups,fit):
    cells=[g["bough_angle"]for g in groups if (g["phase"]==0)==fit]
    return {n:{c:{k:sum(z[n][c][k]for z in cells)for k in cells[0][n][c]}
               for c in ("all","exact")}for n in ANGLE}


def verify(data,old):
    assert data["sha256"]==sources() and old==e.read("energy_glade")
    assert data["methods"]==list(NAMES) and data["commit"]==COMMIT and data["phase"]=="bough"
    for k,v in old.items():
        if k not in ("phase","commit","sha256","methods","groups","fit","test"):assert data[k]==v
    assert data["bough_fit_delta"]==check_fit(data)
    assert len(data["groups"])==12
    for g,before in zip(data["groups"],old["groups"],strict=True):
        for k,v in before.items():
            if k not in ("scores","support","damaged_tiles"):assert g[k]==v
        assert tuple(g["scores"])==(*before["scores"],*NEW)
        assert all(g["scores"][k]==v for k,v in before["scores"].items())
        assert tuple(g["support"])==prev.CONDITIONS and set(g["bough_pairs"])==set(prev.CONDITIONS)
        assert len(g["damaged_tiles"])==2
        assert tuple(g["bough_surface"])==SURFACE
        assert tuple(g["bough_colour"])==NEW
        assert tuple(g["bough_angle"])==ANGLE
        for name,entry in g["bough_angle"].items():
            assert entry["exact"]["pixels"]==g["bough_colour"]["hazel"]["exact"]
            assert entry["all"]["pixels"]==32*108**2
            assert entry["exact"]["better"]==0
            for z in entry.values():
                assert 0<=z["over1"]<=z["worse"]<=z["eligible"]<=z["higher"]<=z["pixels"]
                assert 0<=z["better"]+z["worse"]<=z["eligible"]<=z["valid"]<=z["pixels"]
            assert all(v<=entry["all"][k]for k,v in entry["exact"].items())
        for a,b in PAIRS:
            t=g["bough_colour"][a]
            assert t==g["bough_colour"][b] and g["bough_angle"][a]==g["bough_angle"][b]
            assert 0<=t["lost_exact"]<=t["exact"]<=32*108**2 and 0<=t["stored_lost"]<=t["exact"]
            assert t["lost_exact"]<=t["lower"]<=32*108**2 and t["stored_lost"]<=t["stored_lower"]<=32*108**2
        for c,rows in g["bough_surface"].items():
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
            assert tuple(g["bough_pairs"][c])==tuple(b for a,b in PAIRS)
            for a,b in PAIRS:
                d=g["bough_pairs"][c][b]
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
                    t=g["bough_parts"][n]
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
        assert data["paired_bough"][part]==paired(data["groups"],fit)
        assert data["parts_bough"][part]==pooled_parts(data["groups"],fit)
        assert data["colour_bough"][part]==pooled_colour(data["groups"],fit)
        assert data["angle_bough"][part]==pooled_angle(data["groups"],fit)
        assert data["surface_bough"][part]==surface_summary(data["groups"],fit)
        for c,rows in data["surface_bough"][part].items():
            mode="full" if not c.startswith("fake") else c
            for a,b in PAIRS:
                ref=data[part]["all"]["comparison"][a][mode]
                assert all(abs(ref[k]-v)<1.e-10 for k,v in rows[b]["baseline"].items())
        for n in NEW:
            r=data[part]["all"]["comparison"][n]
            assert abs(sum(data["parts_bough"][part][n].values())-r["full"]["N3"]**2)<1.e-9
            print(part,n,*[f"{k}={r['full'][k]:.6f}" for k in e.FIELDS],
                  *[f"{c}={r[c]['shift']:.6f}" for c in prev.CONDITIONS[1:]])


def training_group(g,fit):
    index=STYLES.index(g["style"])
    for n in NEW:
        result=fit[CHOICE[n]]
        t=g["support"]["full"][n]
        metrics=[t[k]for k in ("N1","X","Q","N3")]
        np.testing.assert_allclose(metrics,result["scores"][index],atol=1.e-9,rtol=0.)
        if result["loss"] is not None:
            rec=g["bough_colour"][n]
            assert [rec["lost_exact"],rec["stored_lost"]]==result["loss"][index],(n,rec)
        v3=g["support"]["full"]["V3"]
        assert t["N1"]<v3["N1"] and t["N3"]<v3["N3"] and t["X"]>v3["X"] and t["Q"]>v3["Q"]


def run(folder,old):
    hashes=sources()
    fit=records()
    import boughmodel
    import glademodel
    data=dict(old,groups=[],commit=COMMIT,methods=list(NAMES),phase="bough",sha256=hashes)
    for style in STYLES:
        x,p,q,one,three=e.s.st.read(folder,style)
        def v3(rgb):
            a,b,c=rgb
            return c+e.s.st.boost(a,b,c)
        refs=[v3((x,p,q))]+[v3(prev.fake((x,p,q),i))for i in (0,1)]
        for b in old["groups"]:
            if b["style"]!=style:continue
            a,u,v,n1,n3,*ref=[e.s.sub(z,b["phase"]) for z in (x,p,q,one,three,*refs)]
            row=observe((a,u,v),dict(X=a,Q=v,N3=n3,N1=n1),ref,b,glademodel.pic,boughmodel.pic)
            if b["phase"]==0:training_group(row,fit)
            data["groups"].append(row)
            print(style,b["phase"],len(b["ids"]),flush=True)
    for k in ("fit","test"):
        data[k]=split(data["groups"],old[k],k=="fit",data["relative"])
    data["paired_bough"]={k:paired(data["groups"],k=="fit")for k in ("fit","test")}
    data["parts_bough"]={k:pooled_parts(data["groups"],k=="fit")for k in ("fit","test")}
    data["surface_bough"]={k:surface_summary(data["groups"],k=="fit")for k in ("fit","test")}
    data["colour_bough"]={k:pooled_colour(data["groups"],k=="fit")for k in ("fit","test")}
    data["angle_bough"]={k:pooled_angle(data["groups"],k=="fit")for k in ("fit","test")}
    data["bough_fit_delta"]=check_fit(data)
    verify(data,old)
    OUT.write_text(json.dumps(data,allow_nan=False,separators=(",",":"))+"\n")


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    frozen()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path,nargs="?")
    args=parser.parse_args()
    old=e.read("energy_glade")
    glade.verify(old,e.read("energy_crown"))
    if args.data:run(args.data,old)
    else:verify(e.read("energy_bough"),old)
