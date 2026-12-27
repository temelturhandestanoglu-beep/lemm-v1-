"""18. seri. Son çıktı ve yarı güven denetimi. Sabit 17. seri kaydını genişletir."""
import argparse
import json
import os
from pathlib import Path
import sys
from types import FunctionType

sys.dont_write_bytecode = True
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import supportenergy as prev

e,np = prev.e,prev.np
D,STYLES = prev.D,prev.STYLES
COMMIT = "fe265d4cfa594413fa765174ea7760bb07844675"
NEW = ("flint","slate","jasper","chert")
NAMES = (*prev.NAMES,*NEW)
REPLAY = ("talus","mica")
OUT = e.E/"energy_lock.json"
PINS = {
    "lockmodel.py":"0da8b6d0cf759edea97233a3c509e848d14b94606ddb24e0e1167ec0519f393d",
    "lockplan.py":"bd8bb63d1c17fb644ddcad7e470bf643f7763996f6733830bc88d2728d3e9b66",
    "lockshader.py":"3a24039065058d3e554d7a15e5e6f8a04181073d65772b00e09639055a3f7452",
    "lockops.py":"3f8b84e953187235bf4018cdba339b0a4a7bc0ecfb92ad6e4436021d48a31305",
    "lockfit.py":"5515b4fa54d5a052e955b2a9691391702a3b61717c1b42a634556cdc38e1f421",
    "evidence/lockfit.json":"4f9dd5596002058708d7da8a24fb0b37c3c2fcc43bbb2c6f9f317cb789f15538",
    "test_supportenergy.py":"09dced722ca435d32924df15ce3c45348035a0af1f6239b91da11271580d9240",
    "supportenergy.py":"83fb80b96ea5a5c3dbcd18cc2e4a81a0867c0a1c9adb3a28aae0557138d7e21d",
    "evidence/energy_support.json":"a9079bdcf8ff3dcfb64a4fb5a477fa202d188607b71c55db566b4e9f293228c0",
}
aggregate = FunctionType(e.aggregate.__code__,{**vars(e),"NAMES":NAMES})


def sources():
    if not COMMIT:
        raise RuntimeError("Adaylar sabitlenmeden ölçüm yapılamaz")
    hashes = prev.sources()
    for path,h in PINS.items():
        assert e.mat.digest(D/path)==h,path
        hashes["odak/"+path]=h
    fit=e.read("lockfit")
    assert fit["tiles"]==96 and fit["phase"]==0 and fit["styles"]==list(STYLES)
    assert fit["columns"]==["N1","X","Q","N3"]
    for path,h in fit["inputs"].items():
        assert e.mat.digest(D/path)==h,path
        hashes[str((D/path).resolve().relative_to(e.ROOT))]=h
    for name in ("lockenergy.py","test_lockenergy.py"):
        hashes["odak/"+name]=e.mat.digest(D/name)
    return hashes


def controls():
    # Önceki dört onarımdan yalnız Talus ve Mica. Değişiklik bu işlevin yerel sözlüğünde.
    import supportmodel as m
    scope = dict(vars(m),PLAN={n:m.PLAN[n] for n in REPLAY})
    for f in (m.restore,m.pic):
        fn=FunctionType(f.__code__,scope,f.__name__,f.__defaults__,f.__closure__)
        fn.__kwdefaults__=f.__kwdefaults__
        scope[f.__name__]=fn
    return scope["pic"]


def cases(pic,rgb,damaged):
    # Ölçüm hedefleri ve V3 bu arayüze hiç girmiyor.
    yield "full",rgb,pic(*rgb)
    for slot,trial in enumerate(damaged):
        yield "half_"+str(slot),rgb,prev.partial(pic,rgb,slot)
        yield "fake_"+str(slot),trial,prev.partial(pic,trial,slot)


def static_delta(y,t):
    assert y.shape==t.shape and y.dtype==t.dtype==np.float64
    return dict(bits_differ=int(np.count_nonzero(y.view(np.uint64)!=t.view(np.uint64))),
                max_codes=float(255.*np.max(abs(y-t))),rms=e.s.rms(255.*(y-t)))


def observe(rgb,targets,ref,old,control,candidate):
    x,p,q=rgb
    for a in rgb:
        a.flags.writeable=False
    damaged = [prev.fake(rgb,slot) for slot in range(2)]
    scores = dict(old["scores"])
    values = {k:dict(v) for k,v in old["support"].items()}
    tiles = [dict(v) for v in old["damaged_tiles"]]
    checks = {}
    assert old["distortion"]==[prev.distortion(rgb,r,i) for i,r in enumerate(damaged)]
    for n,z in targets.items():
        assert e.rms_by_tile(z,targets)==scores[n]

    def take(c,n,y,full,live):
        cell,metrics = prev.measured(y,targets,p,full,live)
        if n in NEW:
            values[c][n]=metrics
        else:
            assert metrics==old["support"][c][n],(n,c)
        if c=="full":
            cell.pop("shift")
            if n in NEW:
                scores[n]=cell
            else:
                assert scores[n]==cell
        if c.startswith("fake"):
            slot=int(c[-1])
            if n in NEW:
                tiles[slot][n]=cell
            else:
                assert tiles[slot][n]==cell

    take("full","V3",ref[0],ref[0],rgb)
    for i in (0,1):
        assert values["half_"+str(i)]["V3"]==values["full"]["V3"]
        take("fake_"+str(i),"V3",ref[i+1],ref[0],damaged[i])
    for c,live,images in cases(control,rgb,damaged):
        if c=="full":
            base=images
            settled=base["talus"]
            assert static_delta(base["mica"],settled)["bits_differ"]==0
        for n in REPLAY:
            take(c,n,images[n],base[n],live)
    for c,live,images in cases(candidate,rgb,damaged):
        assert tuple(images)==NEW
        if c=="full":
            full=images
            checks={n:static_delta(y,settled) for n,y in full.items()}
        for n,y in images.items():
            take(c,n,y,full[n],live)
    return dict(old,scores=scores,support=values,damaged_tiles=tiles,lock_vs_talus=checks)


def table(groups,old,bounds):
    # Önceki ayrıntılı kayıtlar değiştirilmez. Yeni ölçülerin referansı aynı hücre.
    result = dict(old,comparison=dict(old["comparison"]))
    total = aggregate(groups)
    assert total["tiles"]==old["tiles"]
    rows = result["methods"] = total["methods"]
    for n,before in old["methods"].items():
        assert all(v==before[k] for k,v in rows[n].items()),n
        rows[n] = before
    def flatten(n,slot=None):
        def src(g):
            return g["scores"][n] if slot is None else g["damaged_tiles"][slot][n]
        fields = ("N1","N3") if slot is None else ("N1","N3","shift")
        return {k:[v for g in groups for v in src(g)[k]] for k in fields}
    static = {n:flatten(n) for n in (*prev.CHECK,*NEW)}
    damaged = [{n:flatten(n,i) for n in static} for i in (0,1)]
    for n in NEW:
        if bounds==e.LIMITS:
            rows[n]["training_bounds"] = e.meets(rows[n])
        rec = result["comparison"][n] = dict(vs={k:prev.prior.paired(static[n],static[k]) for k in prev.CHECK})
        for c in prev.CONDITIONS:
            z=rec[c]=prev.prior.pool([g["support"][c][n] for g in groups])
            z["alignment"]=prev.prior.alignment(z,old["baseline"])
            z["margin"]=prev.prior.margin(z,bounds)
            z["met"]=sum(v>=0. for v in z["margin"].values())
            if c.startswith("fake"):
                by=damaged[int(c[-1])]
                z["vs"]={k:dict(prev.prior.paired(by[n],by[k]),
                                shift=prev.paired_shift(by[n]["shift"],by[k]["shift"]))for k in prev.CHECK}
                z["worst_shift"]=max(by[n]["shift"])
        for k in e.FIELDS:
            assert abs(rows[n][k]-rec["full"][k])<1.e-10
        assert rows[n]["N3_worse"]==rec["vs"]["V3"]["N3"]["worse"]
    return result


def split(groups,old,fit,bounds):
    cells=[g for g in groups if (g["phase"]==0)==fit]
    whole=table(cells,old["all"],e.LIMITS)
    styles={s:table([g for g in cells if g["style"]==s],old["styles"][s],bounds[s]) for s in STYLES}
    assert whole["tiles"]==(96 if fit else 288)
    passes=dict(old["relative_passes"])
    for n in NEW:
        passes[n]={c:sum(t["comparison"][n][c]["met"] for t in styles.values()) for c in prev.CONDITIONS}
    return dict(old,all=whole,styles=styles,relative_passes=passes)


def training_delta(training,fit):
    # Matris çarpımı ve adayın doğrudan hesabını stil bazında karşılaştır.
    modes=("pooled","pooled","relative","relative")
    stages=("projected","guarded")*2
    out={}
    for n,mode,stage in zip(NEW,modes,stages,strict=True):
        target=fit["chosen"][mode]
        final=fit["history"][mode][target][-1]
        assert final["passed"]
        rec=out[n]=dict(mode=mode,stage=stage,target=target,styles={})
        for style,scores in zip(STYLES,final["measures"][stage],strict=True):
            y=training["styles"][style]["methods"][n]
            rec["styles"][style]={k:y[k]-v for k,v in zip(fit["columns"],scores,strict=True)}
    return out


def verify(data,old):
    assert old==e.read("energy_support") and data["sha256"]==sources()
    assert data["methods"]==list(NAMES) and data["commit"]==COMMIT and data["phase"]=="lock"
    for k,v in old.items():
        if k not in ("commit","sha256","methods","groups","fit","test"):
            assert data[k]==v
    assert data["fit_delta"]==training_delta(data["fit"],e.read("lockfit"))
    assert len(data["groups"])==12
    for g,b in zip(data["groups"],old["groups"],strict=True):
        assert all(g[k]==v for k,v in b.items() if k not in ("scores","support","damaged_tiles"))
        assert all(g["scores"][n]==v for n,v in b["scores"].items())
        assert g["scores"].keys()==b["scores"].keys()|set(NEW)
        assert tuple(g["support"])==prev.CONDITIONS
        assert tuple(g["lock_vs_talus"])==NEW
        for slot,rows in enumerate(g["damaged_tiles"]):
            assert tuple(rows)==(*prev.CHECK,*NEW)
            assert all(rows[n]==v for n,v in b["damaged_tiles"][slot].items())
        for n in NEW:
            info=g["lock_vs_talus"][n]
            assert 0<=info["bits_differ"]<=32*108*108*3
            assert 0.<=info["rms"]<=info["max_codes"]+1.e-10<=255.+1.e-10
            if not info["bits_differ"]:
                assert info["max_codes"]==0. and g["scores"][n]==b["scores"]["talus"]
        for c,rows in g["support"].items():
            assert tuple(rows)==(*prev.CHECK,*NEW)
            assert all(rows[n]==v for n,v in b["support"][c].items())
            for n in NEW:
                r=rows[n]
                assert np.isfinite(list(r.values())).all() and min(r.values())>=0.
                assert r["changed8"]<=32*108**2
                if c.startswith("fake"):
                    src=g["damaged_tiles"][int(c[-1])][n]
                    fields=(*e.FIELDS,"shift")
                else:
                    assert abs(r["P"]-r["live_P"])<1.e-10 and abs(r["Q"]-r["live_Q"])<1.e-10
                    if c!="full":
                        continue
                    assert r["shift"]==r["changed8"]==0
                    src=g["scores"][n]
                    fields=e.FIELDS
                assert tuple(src)==fields
                for k in fields:
                    v=np.array(src[k])
                    assert v.shape==(32,) and v.min()>=0. and abs(e.s.rms(v)-r[k])<1.e-10
    for part in ("fit","test"):
        assert data[part]==split(data["groups"],old[part],part=="fit",data["relative"])
        for n in NEW:
            row=data[part]["all"]["comparison"][n]
            print(part,n,*[f"{k}={row['full'][k]:.6f}" for k in e.FIELDS],
                  *[f"{c}={row[c]['shift']:.6f}" for c in prev.CONDITIONS[1:]])


def run(folder,old):
    hashes=sources()
    import lockmodel
    control=controls()
    data=dict(old,groups=[],commit=COMMIT,methods=list(NAMES),phase="lock",sha256=hashes)
    for style in STYLES:
        x,p,q,one,three=e.s.st.read(folder,style)
        def v3(rgb):
            a,b,c=rgb
            return c+e.s.st.boost(a,b,c)
        refs=[v3((x,p,q))]+[v3(prev.fake((x,p,q),i)) for i in (0,1)]
        for b in old["groups"]:
            if b["style"]!=style:
                continue
            a,u,v,n1,n3,*ref=[e.s.sub(z,b["phase"]) for z in (x,p,q,one,three,*refs)]
            row=observe((a,u,v),dict(X=a,Q=v,N3=n3,N1=n1),ref,b,control,lockmodel.pic)
            data["groups"].append(row)
            print(style,b["phase"],32,flush=True)
    for k in ("fit","test"):
        data[k]=split(data["groups"],old[k],k=="fit",data["relative"])
    data["fit_delta"]=training_delta(data["fit"],e.read("lockfit"))
    verify(data,old)
    OUT.write_text(json.dumps(data,allow_nan=False,separators=(",",":"))+"\n")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Denetimler etkin olmalı")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path,nargs="?")
    args=parser.parse_args()
    old=e.read("energy_support")
    prev.verify(old,e.read("energy_spectrum"))
    if args.data:
        run(args.data,old)
    else:
        verify(e.read("energy_lock"),old)
