"""23. seri. Durağan çıkış, değişmeyen çiftte güven ve eksiltilmiş çift karşılaştırması."""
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
import boughenergy as bough

grove=bough.grove

e,np,prev,lock=grove.e,grove.np,grove.prev,grove.lock
D,STYLES=grove.D,grove.STYLES
COMMIT="3caa5abf45b1ee66977f7f2f68386b47a60a39b2"
NEW=("olive","cherry","plum","quince")
PAIRS=(NEW[:2],NEW[2:])
EQUAL=PAIRS
TRAIN={"single":22,"fork":28}
CHOICE=dict(olive="single",cherry="single",plum="fork",quince="fork")
NAMES=(*bough.NAMES,*NEW)
CHECK=(*bough.CHECK,*bough.NEW)
REPLAY=bough.NEW
OUT=e.E/"energy_orchard.json"
PINS={
    "orchardmodel.py": "4735c2d770ff1f9e76e56cca601aa239cfcd665320ac1b50c2148b1f7ce971d9",
    "orchardplan.py": "24a9a7acc8ead78b2d793e0455a71c306b7e2132602cd3da2b616bba41696393",
    "orchardshader.py": "f3ceee451fa7cd7f910259f24613aeeeb3b944935d0e18efeb3dfedaad31e8fa",
    "test_orchardmodel.py": "6d44731ae01b1a4e65500a3781afaef892be1646af2f14fa6bee99d8a33e0d2b",
    "boughenergy.py": "284d5479d70e3566ab35f1742822a8ca6b5e024228187d2710f906f372a624a8",
    "test_boughenergy.py": "f8006f86ff8e4a9bac9f01ab779d0dd290f506285a1f93c9a7d33cd5e0eec2c0",
    "evidence/energy_bough.json": "ae01e363dc92a2e3f59d2dd55619349518a67f4864db24a388a8dbdac52e2d2e",
    "evidence/regiontail.json": "3b62044a243ae06e759509b55b41d33a8f5340d15e3c4c23f21cd3cb170961c4",
    "ORCHARD-PLAN.md": "c3349e97b21e6b75def09c674287ddbdeb5ccd1737478776b0288cf5ae0df4f4"
}


def frozen():
    if not (len(COMMIT)==40 and PINS and NEW and TRAIN):
        raise RuntimeError("Adaylar ve eğitim kaydı sabitlenmeden ölçüm yapılamaz")


def sources():
    frozen()
    hashes=bough.sources()
    inputs=e.read("regiontail")["pins"].items()
    for key,digest in (*PINS.items(),*inputs):
        assert e.mat.digest(D/key)==digest,key
        path=str((D/key).resolve().relative_to(e.ROOT))
        assert hashes.setdefault(path,digest)==digest,path
    for key in ("orchardenergy.py","test_orchardenergy.py"):
        hashes["odak/"+key]=e.mat.digest(D/key)
    return hashes


compare_training=bough.compare_training
difference=bough.difference
error_parts=bough.error_parts


def records():
    frozen()
    import orchardplan
    assert orchardplan.SELECT==CHOICE and tuple(orchardplan.PLAN)==NEW and orchardplan.PAIRS==PAIRS
    doc=e.read("regiontail")
    assert doc["phase"]==0 and np.shape(doc["reference"])==(96,2)
    out={}
    for key,width in TRAIN.items():
        choices=[(tag,h[-1])for tag,h in doc["trials"].items()
                 if tag.startswith(key+"/")and h[-1]["w"]==orchardplan.W[key]]
        (tag,t),=choices
        assert tag=={"single":"single/0","fork":"fork/1"}[key]
        w=t["w"]
        assert t["passed"] and len(w)==width and t["miss"]==0
        assert all(k*8192.==round(k*8192.)for k in w) and 0.<=min(w[16:])<=max(w[16:])<=1.
        assert len(t["local"]["stored"])==3
        out[key]=dict(source="regiontail/"+tag,scores=t["scores"]["projected"],
                      loss=[r["loss"]for r in t["local"]["stored"]],
                      stored=[r["mse"] for r in t["local"]["stored"]])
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


ANGLE=("V3","hazel","aspen",*NEW)


angle=bough.angle
colour=bough.colour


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
    return reduce_pairs([dict(g,grove_pairs=g["orchard_pairs"])for g in groups],fit)


SURFACE=bough.SURFACE
surface_cases=bough.surface_cases
surface_reference=bough.surface_reference
surface=FunctionType(bough.surface.__code__,globals())


def surface_summary(groups,fit):
    sub=[g for g in groups if (g["phase"]==0)==fit]
    out={}
    for c in SURFACE:
        o=out[c]={}
        for a,b in PAIRS:
            rows=[g["orchard_surface"][c][b]for g in sub]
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


def stored(y,targets):
    y8=np.rint(y.astype(np.float16).astype(float)*255.)/255.
    return np.column_stack([np.mean(((y8-targets[k]).reshape(len(y),-1)*255.)**2,axis=1)
                            for k in ("N1","N3")]).tolist()


def tail(mse,ref):
    # regiontail ile aynı ölçek. 96 × 2 için 24, 288 × 2 için 72 kayıp.
    assert mse.shape==ref.shape and mse.shape[1]==2 and mse.size%8==0
    assert np.isfinite(mse).all() and np.isfinite(ref).all() and min(mse.min(),ref.min())>=0.
    r=(mse-ref)/(ref+1.)
    j=int(np.argmax(r))
    i,k=divmod(j,2)
    n=r.size//8
    return dict(n=r.size,top=n,lost=(r>1.e-10).sum(0).tolist(),tail=float(np.sort(r.ravel())[-n:].mean()),
                worst=float(r[i,k]),at=[i,k],rms=np.sqrt(np.mean(mse,0)).tolist())


def tails(groups,fit):
    rows=[r for r in groups if (r["phase"]==0)==fit]
    ids=[(r["style"],i)for r in rows for i in r["ids"]]
    assert len(ids)==(96 if fit else 288) and len(set(ids))==len(ids)
    def squared(n):
        return np.square(np.column_stack([np.concatenate([r["scores"][n][k]for r in rows])
                                          for k in ("N1","N3")]))
    def output(n):
        return np.concatenate([r["orchard_stored"][n]for r in rows])
    base=squared("V3")
    if fit:
        ref=np.asarray(e.read("regiontail")["reference"])
        np.testing.assert_allclose(base,ref,atol=1.e-9,rtol=0.)
        base=ref
    result={}
    for n in ANGLE:
        record=result[n]={}
        # Eğitimde kullanılan V3, FP64 çıktısıdır. Eş saklamayı ayrıca bildir.
        for stage,y,b in (("projected",squared(n),base),("stored",output(n),base),
                          ("stored_vs_stored",output(n),output("V3"))):
            item=record[stage]=tail(y,b)
            i,j=item["at"]
            item["site"]=[*ids[i],("N1","N3")[j]]
    if fit:
        doc=e.read("regiontail")
        for n,entry in records().items():
            k=entry["source"].split("/",1)[1]
            exact=doc["trials"][k][-1]["metrics"]["stored"]
            for method in NEW:
                if CHOICE[method]!=n:continue
                record=result[method]["stored"]
                for field in ("tail","worst","at","lost","rms"):
                    np.testing.assert_allclose(record[field],exact[field],atol=1.e-10,rtol=0.)
    return result


def observe(rgb,targets,ref,old,control,candidate):
    parts={}
    colours={}
    codes={"V3":stored(ref[0],targets)}
    angles={"V3":angle(ref[0],rgb[2],targets["N3"])}
    def replay(*args,**kwargs):
        outputs=control(*args,**kwargs)
        if not kwargs:
            for n in ("hazel","aspen"):
                angles[n]=angle(outputs[n],rgb[2],targets["N3"])
                codes[n]=stored(outputs[n],targets)
        return outputs
    def evaluated(*args,**kwargs):
        # Hedef yalnız aday döndükten sonra görülür.
        outputs=candidate(*args,**kwargs)
        if not kwargs:
            angles.update({n:angle(y,rgb[2],targets["N3"])for n,y in outputs.items()})
            colours.update({n:colour(y,rgb[2],targets["N3"])for n,y in outputs.items()})
            parts.update({n:error_parts(y,targets["N3"])for n,y in outputs.items()})
            codes.update({n:stored(y,targets)for n,y in outputs.items()})
        return outputs
    group=measure(rgb,targets,ref,old,replay,evaluated)
    group["orchard_angle"]=angles
    group["orchard_stored"]=codes
    # Yeni eşleştirmeler önceki Grove verisinin üzerine yazılmaz.
    group["orchard_pairs"]=group["grove_pairs"]
    group["grove_pairs"]=old["grove_pairs"]
    group["orchard_parts"]=parts
    group["orchard_colour"]=colours
    group["orchard_surface"]=surface(candidate,rgb,targets,group)
    return group


def pooled_parts(groups,fit):
    cells=[g for g in groups if (g["phase"]==0)==fit]
    return {n:{k:float(np.mean([g["orchard_parts"][n][k]for g in cells]))
               for k in ("light","colour")}for n in NEW}


def pooled_colour(groups,fit):
    cells=[g for g in groups if (g["phase"]==0)==fit]
    return {n:{k:sum(g["orchard_colour"][n][k]for g in cells)
               for k in cells[0]["orchard_colour"][n]}for n in NEW}


def pooled_angle(groups,fit):
    cells=[g["orchard_angle"]for g in groups if (g["phase"]==0)==fit]
    return {n:{c:{k:sum(z[n][c][k]for z in cells)for k in cells[0][n][c]}
               for c in ("all","exact")}for n in ANGLE}


def verify(data,old):
    assert data["sha256"]==sources() and old==e.read("energy_bough")
    assert data["methods"]==list(NAMES) and data["commit"]==COMMIT and data["phase"]=="orchard"
    for k,v in old.items():
        if k not in ("phase","commit","sha256","methods","groups","fit","test"):assert data[k]==v
    assert data["orchard_fit_delta"]==check_fit(data)
    assert len(data["groups"])==12
    for g,before in zip(data["groups"],old["groups"],strict=True):
        for k,v in before.items():
            if k not in ("scores","support","damaged_tiles"):assert g[k]==v
        assert tuple(g["scores"])==(*before["scores"],*NEW)
        assert all(g["scores"][k]==v for k,v in before["scores"].items())
        assert tuple(g["support"])==prev.CONDITIONS and set(g["orchard_pairs"])==set(prev.CONDITIONS)
        assert len(g["damaged_tiles"])==2
        assert tuple(g["orchard_surface"])==SURFACE
        assert tuple(g["orchard_colour"])==NEW
        assert tuple(g["orchard_angle"])==ANGLE and tuple(g["orchard_stored"])==ANGLE
        for n,z in g["orchard_stored"].items():
            assert np.shape(z)==(32,2) and np.isfinite(z).all() and 0.<=np.min(z)<=np.max(z)<=255.**2
        for name,entry in g["orchard_angle"].items():
            assert entry["exact"]["pixels"]==g["orchard_colour"]["olive"]["exact"]
            assert entry["all"]["pixels"]==32*108**2
            assert entry["exact"]["better"]==0
            for z in entry.values():
                assert 0<=z["over1"]<=z["worse"]<=z["eligible"]<=z["higher"]<=z["pixels"]
                assert 0<=z["better"]+z["worse"]<=z["eligible"]<=z["valid"]<=z["pixels"]
            assert all(v<=entry["all"][k]for k,v in entry["exact"].items())
        for a,b in PAIRS:
            assert g["orchard_stored"][a]==g["orchard_stored"][b]
            t=g["orchard_colour"][a]
            assert t==g["orchard_colour"][b] and g["orchard_angle"][a]==g["orchard_angle"][b]
            assert 0<=t["lost_exact"]<=t["exact"]<=32*108**2 and 0<=t["stored_lost"]<=t["exact"]
            assert t["lost_exact"]<=t["lower"]<=32*108**2 and t["stored_lost"]<=t["stored_lower"]<=32*108**2
        for c,rows in g["orchard_surface"].items():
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
            assert tuple(g["orchard_pairs"][c])==tuple(b for a,b in PAIRS)
            for a,b in PAIRS:
                d=g["orchard_pairs"][c][b]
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
                    t=g["orchard_parts"][n]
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
        assert data["paired_orchard"][part]==paired(data["groups"],fit)
        assert data["parts_orchard"][part]==pooled_parts(data["groups"],fit)
        assert data["colour_orchard"][part]==pooled_colour(data["groups"],fit)
        assert data["angle_orchard"][part]==pooled_angle(data["groups"],fit)
        assert data["tail_orchard"][part]==tails(data["groups"],fit)
        assert data["surface_orchard"][part]==surface_summary(data["groups"],fit)
        for c,rows in data["surface_orchard"][part].items():
            mode="full" if not c.startswith("fake") else c
            for a,b in PAIRS:
                ref=data[part]["all"]["comparison"][a][mode]
                assert all(abs(ref[k]-v)<1.e-10 for k,v in rows[b]["baseline"].items())
        for n in NEW:
            r=data[part]["all"]["comparison"][n]
            assert abs(sum(data["parts_orchard"][part][n].values())-r["full"]["N3"]**2)<1.e-9
            print(part,n,*[f"{k}={r['full'][k]:.6f}" for k in e.FIELDS],
                  *[f"{c}={r[c]['shift']:.6f}" for c in prev.CONDITIONS[1:]])


def training_group(g,fit):
    index=STYLES.index(g["style"])
    for n in NEW:
        result=fit[CHOICE[n]]
        t=g["support"]["full"][n]
        metrics=[t[k]for k in ("N1","X","Q","N3")]
        np.testing.assert_allclose(metrics,result["scores"][index],atol=1.e-9,rtol=0.)
        rec=g["orchard_colour"][n]
        assert rec["stored_lost"]==result["loss"][index],(n,rec)
        np.testing.assert_allclose(g["orchard_stored"][n],result["stored"][index],atol=1.e-9,rtol=0.)
        v3=g["support"]["full"]["V3"]
        assert t["N1"]<v3["N1"] and t["N3"]<v3["N3"] and t["X"]>v3["X"] and t["Q"]>v3["Q"]


def blocked(predictor,tiles=2):
    # Her öğe ayrı bir bölge, çevre hesapları bölge sınırlarını aşmıyor.
    def predict(*args,**kw):
        parts=[]
        for i in range(0,len(args[0]),tiles):
            s=slice(i,i+tiles)
            opts={k:v[s] if isinstance(v,np.ndarray)and v.ndim else v for k,v in kw.items()}
            parts.append(predictor(*(x[s]for x in args),**opts))
        assert all(tuple(r)==tuple(parts[0])for r in parts)
        return {n:np.concatenate([r[n]for r in parts])for n in parts[0]}
    return predict


def run(folder,old):
    hashes=sources()
    fit=records()
    import orchardmodel
    import boughmodel
    data=dict(old,groups=[],commit=COMMIT,methods=list(NAMES),phase="orchard",sha256=hashes)
    for style in STYLES:
        x,p,q,one,three=e.s.st.read(folder,style)
        def v3(rgb):
            a,b,c=rgb
            return c+e.s.st.boost(a,b,c)
        refs=[v3((x,p,q))]+[v3(prev.fake((x,p,q),i))for i in (0,1)]
        for b in old["groups"]:
            if b["style"]!=style:continue
            a,u,v,n1,n3,*ref=[e.s.sub(z,b["phase"]) for z in (x,p,q,one,three,*refs)]
            row=observe((a,u,v),dict(X=a,Q=v,N3=n3,N1=n1),ref,b,blocked(boughmodel.pic),blocked(orchardmodel.pic))
            if b["phase"]==0:training_group(row,fit)
            data["groups"].append(row)
            print(style,b["phase"],len(b["ids"]),flush=True)
    for k in ("fit","test"):
        data[k]=split(data["groups"],old[k],k=="fit",data["relative"])
    data["paired_orchard"]={k:paired(data["groups"],k=="fit")for k in ("fit","test")}
    data["parts_orchard"]={k:pooled_parts(data["groups"],k=="fit")for k in ("fit","test")}
    data["surface_orchard"]={k:surface_summary(data["groups"],k=="fit")for k in ("fit","test")}
    data["colour_orchard"]={k:pooled_colour(data["groups"],k=="fit")for k in ("fit","test")}
    data["angle_orchard"]={k:pooled_angle(data["groups"],k=="fit")for k in ("fit","test")}
    data["tail_orchard"]={k:tails(data["groups"],k=="fit")for k in ("fit","test")}
    data["orchard_fit_delta"]=check_fit(data)
    verify(data,old)
    OUT.write_text(json.dumps(data,allow_nan=False,separators=(",",":"))+"\n")


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    frozen()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path,nargs="?")
    args=parser.parse_args()
    old=e.read("energy_bough")
    bough.verify(old,e.read("energy_glade"))
    if args.data:run(args.data,old)
    else:verify(e.read("energy_orchard"),old)
