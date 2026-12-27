"""19. seri. Geçmişsiz özgün ve eksiltilmiş çifti 18. seriyle aynı bölgelerde ölç."""
import argparse
import json
import os
from pathlib import Path
import sys
from types import FunctionType,SimpleNamespace

sys.dont_write_bytecode=True
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import lockenergy as lock

e,np,prev=lock.e,lock.np,lock.prev
STYLES,D=lock.STYLES,lock.D
COMMIT="afc8a369f885c72d223f74f5311c9a162978f0f8"
NEW=("reed","willow","larch","alder")
PAIRS=(NEW[:2],NEW[2:])
WIDTHS=dict(zip(NEW,(8,8,16,16),strict=True))
NAMES=(*lock.NAMES,*NEW)
CHECK=(*prev.CHECK,*lock.NEW)
REPLAY=(*lock.REPLAY,"jasper")
OUT=e.E/"energy_grove.json"
PINS={
    "grovemodel.py":"92138d892f0cfa9314ce432a9b268603e180530f8ba17bca4c848f7618ec4171",
    "groveplan.py":"8f2b24597f6ca7bc3c1d1e3c59cc64c9eb90f42ac61c4aa149e874a1c78716dc",
    "groveshader.py":"7b6fdc7d21c8e72d55680ac80e28da7fae58a0d4201028c0189e8649c320b9e2",
    "grovetrain.py":"3b8ec6a405d1e7e515734d25d0c2c6ba6a8837075629dcc5e885a89ea2dada6f",
    "evidence/energy_lock.json":"f6871b7fcc79aba4dc56926cf0d358a7fe08e73bfabb4a907ef6231991a572b6",
    "lockenergy.py":"17af1b3a9d91e0153d842d91f61fbd093f2a7845980ad6ac3c295a58c50ed1ec",
    "test_lockenergy.py":"57c2baf314c7229ab3fdd5dd9a67f903cc5b52d9165263f4ba4f1aaa05e20e30",
    "GROVE-PLAN.md":"c803d4136d94077cfbb7db876ff5c838a4eccac491a5f5b7e2eff5d85684e657",
    "evidence/sparsegrey.json":"e2409a49cc85f8172ec7a9a3160536105559a7b78ed5914de20f67c77cce414a",
}


def sources():
    if not COMMIT:
        raise RuntimeError("Adaylar sabitlenmeden ölçüm yapılamaz")
    hashes=lock.sources()
    fit=e.read("sparsegrey")
    assert fit["tiles"]==96 and fit["phase"]==0
    for k,v in {**PINS,**fit["source"]}.items():
        assert e.mat.digest(D/k)==v,k
        hashes[str((D/k).resolve().relative_to(e.ROOT))]=v
    for k in ("groveenergy.py","test_groveenergy.py"):
        hashes["odak/"+k]=e.mat.digest(D/k)
    return hashes


def controls():
    # Yalnız Jasper için kullanılan katsayı takımını hesapla.
    import lockmodel as m
    mode=m.PLAN["jasper"][0]
    scope=dict(vars(m),PLAN={"jasper":m.PLAN["jasper"]},W={mode:m.W[mode]})
    for fn in (m.centres,m.pic):
        z=FunctionType(fn.__code__,scope,fn.__name__,fn.__defaults__,fn.__closure__)
        z.__kwdefaults__=fn.__kwdefaults__
        scope[fn.__name__]=z
    support=lock.controls()
    def predict(*args,**kwargs):
        return {**support(*args,**kwargs),**scope["pic"](*args,**kwargs)}
    return predict


def pair_delta(images,full):
    assert tuple(images)==NEW
    out={}
    for a,b in PAIRS:
        d=out[b]=lock.static_delta(images[b],images[a])
        if full:
            assert d["bits_differ"]==0,(a,b,d)
        d["colour"]=e.s.rms(255.*e.s.chroma(images[b]-images[a]))
        d["changed8"]=int(np.any(np.rint(images[b]*255.)!=np.rint(images[a]*255.),axis=-1).sum())
    return out


def training_delta(training,fit):
    # Birleşik eğitimde hedefler sırasıyla N1, X, Q, N3. Sonuçta ek saklama payı yok.
    out={}
    for n,width in WIDTHS.items():
        key=f"free/{width}/7.38"
        rec=fit["methods"][key]["attempts"][-1]
        assert rec["passed"] and len(rec["active"])==width and len(rec["weights"])==width+1
        assert all(k*8192.==round(k*8192.) for k in rec["weights"])
        row=out[n]=dict(key=key,stage="projected",alpha=1.+rec["weights"][-1],styles={})
        for style,values in zip(STYLES,rec["measures"]["projected"],strict=True):
            result=training["styles"][style]["methods"][n]
            d={k:result[k]-v for k,v in zip(("N1","X","Q","N3"),values,strict=True)}
            assert max(map(abs,d.values()))<1.e-9,(n,style,d)
            row["styles"][style]=d
        t=training["all"]["methods"][n]
        assert t["N1"]<=7.38 and t["X"]>=14.03 and t["Q"]>=1.94
    return out


def observe(rgb,targets,ref,old,control,candidate):
    x,p,q=rgb
    for a in rgb:a.flags.writeable=False
    damaged=[prev.fake(rgb,slot)for slot in range(2)]
    scores=dict(old["scores"])
    values={k:dict(v)for k,v in old["support"].items()}
    tiles=[dict(v)for v in old["damaged_tiles"]]
    assert old["distortion"]==[prev.distortion(rgb,r,i)for i,r in enumerate(damaged)]
    for n,z in targets.items():
        assert e.rms_by_tile(z,targets)==scores[n]
    def take(c,n,y,full,live):
        cell,metrics=prev.measured(y,targets,p,full,live)
        if n in NEW:values[c][n]=metrics
        else:assert metrics==old["support"][c][n],(c,n)
        if c=="full":
            cell.pop("shift")
            if n in NEW:scores[n]=cell
            else:assert scores[n]==cell
        if c.startswith("fake"):
            slot=int(c[-1])
            if n in NEW:tiles[slot][n]=cell
            else:assert tiles[slot][n]==cell
    take("full","V3",ref[0],ref[0],rgb)
    for i in (0,1):
        assert values["half_"+str(i)]["V3"]==values["full"]["V3"]
        take("fake_"+str(i),"V3",ref[i+1],ref[0],damaged[i])
    for c,live,images in lock.cases(control,rgb,damaged):
        assert tuple(images)==REPLAY
        if c=="full":base=images
        for n in REPLAY:take(c,n,images[n],base[n],live)
    pairs={}
    for c,live,images in lock.cases(candidate,rgb,damaged):
        pairs[c]=pair_delta(images,c=="full")
        if c=="full":base=images
        for n in NEW:take(c,n,images[n],base[n],live)
    return dict(old,scores=scores,support=values,damaged_tiles=tiles,grove_pairs=pairs)


# Aynı eşik ve göreli koşulları eski tabloların kapsamını değiştirmeden çalıştır.
aggregate=FunctionType(e.aggregate.__code__,{**vars(e),"NAMES":NAMES})
context=dict(vars(lock),NEW=NEW,aggregate=aggregate,prev=SimpleNamespace(**dict(vars(prev),CHECK=CHECK)))
context["table"]=FunctionType(lock.table.__code__,context)
split=FunctionType(lock.split.__code__,context)


def paired(groups,fit):
    sub=[g for g in groups if (g["phase"]==0)==fit]
    out={}
    for a,b in PAIRS:
        out[b]=dict(against=a)
        for c in prev.CONDITIONS:
            rows=[g["grove_pairs"][c][b]for g in sub]
            r=out[b][c]=dict(bits_differ=sum(t["bits_differ"]for t in rows),
                            changed8=sum(t["changed8"]for t in rows),
                            max_codes=max(t["max_codes"]for t in rows))
            for k in ("rms","colour"):
                r[k]=e.s.rms(np.array([t[k]for t in rows]))
            if c.startswith("fake"):
                slot=int(c[-1])
                def collect(n):
                    return {k:[v for g in sub for v in g["damaged_tiles"][slot][n][k]]
                            for k in ("N1","N3","shift")}
                ra,rb=collect(a),collect(b)
                r["vs"]=dict(prev.prior.paired(rb,ra),shift=prev.paired_shift(rb["shift"],ra["shift"]))
    return out


def verify(data,old):
    assert data["sha256"]==sources() and old==e.read("energy_lock")
    assert data["methods"]==list(NAMES) and data["commit"]==COMMIT and data["phase"]=="grove"
    for k,v in old.items():
        if k not in ("phase","commit","sha256","methods","groups","fit","test"):assert data[k]==v
    assert data["grove_fit_delta"]==training_delta(data["fit"],e.read("sparsegrey"))
    assert len(data["groups"])==12
    for g,before in zip(data["groups"],old["groups"],strict=True):
        for k,v in before.items():
            if k not in ("scores","support","damaged_tiles"):assert g[k]==v
        assert tuple(g["scores"])==(*before["scores"],*NEW)
        assert all(g["scores"][k]==v for k,v in before["scores"].items())
        assert tuple(g["support"])==prev.CONDITIONS
        assert set(g["grove_pairs"])==set(prev.CONDITIONS)
        assert len(g["damaged_tiles"])==2
        for slot,rows in enumerate(g["damaged_tiles"]):
            assert tuple(rows)==(*CHECK,*NEW)
            assert all(rows[k]==v for k,v in before["damaged_tiles"][slot].items())
        for c,rows in g["support"].items():
            assert tuple(rows)==(*CHECK,*NEW)
            assert all(rows[k]==v for k,v in before["support"][c].items())
            for a,b in PAIRS:
                d=g["grove_pairs"][c][b]
                assert 0<=d["bits_differ"]<=32*108**2*3 and 0<=d["changed8"]<=32*108**2
                assert 0.<=d["rms"]<=d["max_codes"]+1.e-10<=255.+1.e-10
                assert 0.<=d["colour"]<=510.
                if c=="full":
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
                    src=g["scores"][n]
                    fields=e.FIELDS
                assert tuple(src)==fields
                for k in fields:
                    v=np.asarray(src[k])
                    assert v.shape==(32,) and v.min()>=0. and abs(e.s.rms(v)-r[k])<1.e-10
    for part in ("fit","test"):
        fit=part=="fit"
        assert data[part]==split(data["groups"],old[part],fit,data["relative"])
        assert data["paired_grove"][part]==paired(data["groups"],fit)
        for n in NEW:
            r=data[part]["all"]["comparison"][n]
            print(part,n,*[f"{k}={r['full'][k]:.6f}" for k in e.FIELDS],
                  *[f"{c}={r[c]['shift']:.6f}" for c in prev.CONDITIONS[1:]])


def run(folder,old):
    hashes=sources()
    import grovemodel
    assert tuple(grovemodel.PLAN)==NEW
    control=controls()
    data=dict(old,groups=[],commit=COMMIT,methods=list(NAMES),phase="grove",sha256=hashes)
    for style in STYLES:
        x,p,q,one,three=e.s.st.read(folder,style)
        def v3(rgb):
            a,b,c=rgb
            return c+e.s.st.boost(a,b,c)
        refs=[v3((x,p,q))]+[v3(prev.fake((x,p,q),i))for i in (0,1)]
        for b in old["groups"]:
            if b["style"]!=style:continue
            a,u,v,n1,n3,*ref=[e.s.sub(z,b["phase"]) for z in (x,p,q,one,three,*refs)]
            row=observe((a,u,v),dict(X=a,Q=v,N3=n3,N1=n1),ref,b,control,grovemodel.pic)
            data["groups"].append(row)
            print(style,b["phase"],len(b["ids"]),flush=True)
    for k in ("fit","test"):
        data[k]=split(data["groups"],old[k],k=="fit",data["relative"])
    data["paired_grove"]={k:paired(data["groups"],k=="fit")for k in ("fit","test")}
    data["grove_fit_delta"]=training_delta(data["fit"],e.read("sparsegrey"))
    verify(data,old)
    OUT.write_text(json.dumps(data,allow_nan=False,separators=(",",":"))+"\n")


if __name__=="__main__":
    if not __debug__ or not COMMIT:raise RuntimeError("Sabit kaynağı ve denetimleri kontrol edin")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path,nargs="?")
    args=parser.parse_args()
    old=e.read("energy_lock")
    lock.verify(old,e.read("energy_support"))
    if args.data:run(args.data,old)
    else:verify(e.read("energy_grove"),old)
