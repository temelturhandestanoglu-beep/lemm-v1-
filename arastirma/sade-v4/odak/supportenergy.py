"""Destek serisini tam güven, sabit çift ve eksiltilmiş çift üzerinde ayrı ölç."""
import argparse
import json
import os
from pathlib import Path
import sys
from types import FunctionType

sys.dont_write_bytecode = True
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import spectrumenergy as prior
import share

e,np = prior.e,prior.np
D,STYLES = e.D,prior.STYLES
OUT = e.E/"energy_support.json"
COMMIT = "028577ca956afb07a83007f137945a717c6ea933"
NEW = ("cairn","talus","mica","shale")
NAMES = (*prior.previous.NAMES,*prior.NEW,*NEW)
CHECK = (*prior.CHECK,*NEW)
CONDITIONS = ("full","half_0","half_1","fake_0","fake_1")
GAP = .5
PINS = {
    "supportmodel.py":"ccdf37b0e0d5bc81c5bbc82eb29cc3ffb17297f29d7b76c566f89c5234249fe6",
    "supportplan.py":"d482ca71bf9f9d48b401654a12792aeb05661b281f981d6c402fd2df8002a0ce",
    "supportfit.py":"ce15510caccf0caf4f195bc08867d5f8ea5fbf9bc23894df83fbe9b24f1481ef",
    "supportshader.py":"c0bc30fe9eea025e0e362b87129e7af870f341ff0a5bc43e9809195fbfedd7b6",
    "evidence/supportfit.json":"a0e731b17d665cbab2928c61a099f525a8b61e7b7a63d3c4d36b7342bb002502",
    "evidence/energy_spectrum.json":"3b6b07429fa8ac0617f80fe6f20b7dfaa042615a569833e4f77c289bc75435c5",
    "spectrumenergy.py":"7aa9147fe6266bc7ba4b82df16b5c321a7ecd42724c7e70d281160c6de0d46e6",
    "share.py":"84de4893e2c4770cd9750d397111f43b0b7e5162ba04f0a60493bec044fab39d",
    "evidence/share.json":"e811352ea7fe1ba1c34bba8c9fa62e3032c6e7a62d623a4943fff8aa75b117c9",
}
aggregate = FunctionType(e.aggregate.__code__,{**vars(e),"NAMES":NAMES})


def sources():
    if not COMMIT:
        raise RuntimeError("Adaylar henüz sabitlenmedi")
    hashes = prior.sources()
    for k,h in PINS.items():
        assert e.mat.digest(D/k)==h,k
        hashes["odak/"+k] = h
    fit = e.read("supportfit")
    assert fit["tiles"]==96 and fit["phase"]==0 and fit["styles"]==list(STYLES)
    for k in ("supportenergy.py","test_supportenergy.py"):
        hashes["odak/"+k] = e.mat.digest(D/k)
    return hashes


def fake(rgb,slot):
    x,p,q = rgb
    u,v = share.fake(x,p-x,q-p,slot,GAP)
    if np.any(u<0.) or np.any(u>1.) or np.any(v<0.) or np.any(v>1.):
        raise ValueError("Geçersiz çift")
    u.flags.writeable = v.flags.writeable = False
    return x,u,v


def distortion(rgb,damaged,slot):
    x,p,q = rgb
    _,u,v = damaged
    change = (v-u)-(q-p) if slot else u-p
    return dict(P=e.s.rms(255.*(u-p)),Q=e.s.rms(255.*(v-q)),
                colour=e.s.rms(255.*e.s.chroma(v-q)),
                detail=e.s.gradient(v-q),fresh=e.s.rms(255.*change),
                fresh_changed_pixels=int((np.max(abs(change)*255.,axis=-1)>1.e-10).sum()))


def repair(rgb,damaged,slot,restore):
    _,p,q=rgb
    _,u,v=damaged
    initial = v-u if slot else u-rgb[0]
    out = {}
    for n,(a,b) in restore(*damaged,slot,GAP).items():
        observed = b-a if slot else a-rgb[0]
        assert np.max(abs(initial-observed))*255.<1.e-10
        assert a.min()>=0. and b.min()>=0. and a.max()<=1. and b.max()<=1.
        out[n]=dict(P=e.s.rms(255.*(a-p)),Q=e.s.rms(255.*(b-q)),
                    colour=e.s.rms(255.*e.s.chroma(b-q)),detail=e.s.gradient(b-q))
    assert tuple(out)==NEW
    return out


def partial(pic,rgb,slot):
    # Yalnız verilen çifti kullan. Asıl a ve b, bozuk çifti çözmek için verilmez.
    return pic(*rgb,slot=slot,gap=GAP,past=None,usable=False,age=0.,change=-1.)


def measured(y,targets,p,full,live):
    # X,P,Q her zaman özgün görüntüler. Canlı çift ayrıca ölçülür.
    tiles,out = prior.measure(y,targets,p,full)
    _,u,v = live
    out.update(live_P=e.s.rms((y-u)*255.),live_Q=e.s.rms((y-v)*255.),
               shift_colour=e.s.rms(255.*e.s.chroma(y-full)),shift_detail=e.s.gradient(y-full))
    tiles["shift"] = np.sqrt(np.mean(((y-full)*255.)**2,axis=(1,2,3))).tolist()
    return tiles,out


def check_equal(new,old):
    assert new.shape==old.shape and new.dtype==old.dtype==np.float64
    changed = int(np.count_nonzero(new.view(np.uint64)!=old.view(np.uint64)))
    peak = float(np.max(abs(new-old))*255.)
    assert peak<=1.e-10,peak
    return dict(bits_differ=changed,max_codes=peak)


def observe(rgb,targets,v3,old,predictors,restore):
    x,p,q = rgb
    for a in rgb:
        a.flags.writeable=False
    damaged = [fake(rgb,slot) for slot in range(2)]
    scores = dict(old["scores"])
    for n,z in dict(targets,V3=v3[0]).items():
        assert e.rms_by_tile(z,targets)==scores[n]
    checks = {}
    sizes = [distortion(rgb,z,i) for i,z in enumerate(damaged)]
    values = {c:{} for c in CONDITIONS}
    damaged_tiles = [{},{}]
    def take(c,n,y,full,live):
        tiles,out = measured(y,targets,p,full,live)
        values[c][n] = out
        if c=="full":
            tiles.pop("shift")
            if n in NEW:
                scores[n] = tiles
            else:
                assert tiles==scores[n]
        if c.startswith("fake"):
            damaged_tiles[int(c[-1])][n] = tiles
        elif n in prior.CHECK:
            ref = old["extra"]["full" if n=="V3" else c][n]
            assert all(out[k]==v for k,v in ref.items()),(n,c)
    take("full","V3",v3[0],v3[0],rgb)
    for slot in range(2):
        values["half_"+str(slot)]["V3"] = values["full"]["V3"]
        take("fake_"+str(slot),"V3",v3[1+slot],v3[0],damaged[slot])
    anchor = None
    for names,pic in predictors:
        full = pic(*rgb)
        if names==NEW:
            assert tuple(full)==NEW
        for n in names:
            if n=="helium":
                anchor=full[n]
            if n in (*NEW,"galena"):
                checks[n]=check_equal(full[n],anchor)
            take("full",n,full[n],full[n],rgb)
        for slot in range(2):
            for prefix,live in (("half_",rgb),("fake_",damaged[slot])):
                outputs = partial(pic,live,slot)
                for n in names:
                    take(prefix+str(slot),n,outputs[n],full[n],live)
    restored = [repair(rgb,damaged[slot],slot,restore) for slot in range(2)]
    return dict(old,scores=scores,support=values,distortion=sizes,identical=checks,restored=restored,
                damaged_tiles=damaged_tiles)


def paired_shift(rows,ref):
    delta = np.square(rows)-np.square(ref)
    return dict(better=int((delta< -1.e-9).sum()),worse=int((delta>1.e-9).sum()))


def table(groups,old,bounds):
    result = dict(old)
    summary = aggregate(groups)
    assert summary["tiles"]==old["tiles"]
    rows = summary["methods"]
    for n,before in old["methods"].items():
        assert all(before[k]==v for k,v in rows[n].items()),n
        rows[n] = before
    for n in NEW:
        if bounds==e.LIMITS:
            rows[n]["training_bounds"]=e.meets(rows[n])
    result["methods"] = rows
    result["distortion"] = []
    for slot in range(2):
        values = [g["distortion"][slot] for g in groups]
        row = prior.pool([{k:v for k,v in r.items() if k!="fresh_changed_pixels"} for r in values])
        row["fresh_changed_pixels"] = sum(r["fresh_changed_pixels"] for r in values)
        result["distortion"].append(row)
    result["restored"] = [{n:prior.pool([g["restored"][slot][n] for g in groups]) for n in NEW}
                          for slot in (0,1)]
    comparison = result["comparison"] = {}
    def flatten(n,slot=None):
        def source(g):
            return g["scores"][n] if slot is None else g["damaged_tiles"][slot][n]
        return {k:[v for g in groups for v in source(g)[k]] for k in
                (("N1","N3") if slot is None else ("N1","N3","shift"))}
    static = {n:flatten(n) for n in CHECK}
    damaged = [{n:flatten(n,i) for n in CHECK} for i in range(2)]
    for n in CHECK:
        r = comparison[n] = dict(vs={k:prior.paired(static[n],static[k]) for k in prior.CHECK})
        for c in CONDITIONS:
            z = r[c] = prior.pool([g["support"][c][n] for g in groups])
            z["alignment"] = prior.alignment(z,old["baseline"])
            z["margin"] = prior.margin(z,bounds)
            z["met"] = sum(v>=0 for v in z["margin"].values())
            if c.startswith("fake"):
                by = damaged[int(c[-1])]
                z["vs"] = {k:dict(prior.paired(by[n],by[k]),
                                   shift=paired_shift(by[n]["shift"],by[k]["shift"]))
                           for k in prior.CHECK}
                z["worst_shift"] = max(by[n]["shift"])
            if c=="full":
                for k in e.FIELDS:
                    assert abs(z[k]-rows[n][k])<1.e-10
                assert rows[n]["N3_worse"]==r["vs"]["V3"]["N3"]["worse"]
    return result


def split(groups,old,fit,bounds):
    cells = [g for g in groups if (g["phase"]==0)==fit]
    whole = table(cells,old["all"],e.LIMITS)
    styles = {s:table([g for g in cells if g["style"]==s],old["styles"][s],bounds[s])
              for s in STYLES}
    assert whole["tiles"]==(96 if fit else 288)
    passes = {n:{c:sum(t["comparison"][n][c]["met"] for t in styles.values())
                 for c in CONDITIONS} for n in CHECK}
    if fit:
        # İlk 96 bölge üzerinde üretilen pay bozulmasını ayrı kayıttan doğrula.
        source = e.read("share")["total"]
        for slot,rec in enumerate(whole["distortion"]):
            base = source[str(slot)][str(GAP)]["unchanged"]
            for k in ("P","Q","colour"):
                assert abs(rec[k]-base[k.lower()]["rms"])<1.e-10
    return dict(old,all=whole,styles=styles,relative_passes=passes)


def verify(data,old):
    assert old==e.read("energy_spectrum") and data["sha256"]==sources()
    assert data["commit"]==COMMIT and data["gap"]==GAP and data["methods"]==list(NAMES)
    assert prior.levels(old)==data["relative"]==old["relative"]
    for k,v in old.items():
        if k not in ("commit","sha256","groups","methods","fit","test"):
            assert data[k]==v
    assert len(data["groups"])==12
    for g,b in zip(data["groups"],old["groups"],strict=True):
        assert all(g[k]==v for k,v in b.items() if k!="scores")
        assert all(g["scores"][n]==row for n,row in b["scores"].items())
        assert g["scores"].keys()==b["scores"].keys()|set(NEW)
        assert set(g["identical"])=={"galena",*NEW}
        for n,v in g["identical"].items():
            assert 0<=v["max_codes"]<=1.e-10 and 0<=v["bits_differ"]<=32*108*108*3
            if v["bits_differ"]==0:
                assert g["scores"][n]==g["scores"]["helium"]
        assert tuple(g["support"])==CONDITIONS
        for c,rows in g["support"].items():
            assert tuple(rows)==CHECK
            for n,z in rows.items():
                assert np.isfinite(list(z.values())).all() and min(z.values())>=0.
                assert z["changed8"]<=32*108**2
                if c=="full":
                    assert z["changed8"]==z["shift"]==0
                if c.startswith("fake"):
                    tiles = g["damaged_tiles"][int(c[-1])][n]
                    for k in (*e.FIELDS,"shift"):
                        v = np.array(tiles[k])
                        assert v.shape==(32,) and v.min()>=0.
                        assert abs(e.s.rms(v)-z[k])<1.e-10
                else:
                    assert abs(z["P"]-z["live_P"])<1.e-10 and abs(z["Q"]-z["live_Q"])<1.e-10
                    if n in prior.CHECK:
                        ref = b["extra"]["full" if n=="V3" else c][n]
                        assert all(z[k]==v for k,v in ref.items())
    for key in ("fit","test"):
        assert data[key]==split(data["groups"],old[key],key=="fit",data["relative"])
        for n in NEW:
            r = data[key]["all"]["comparison"][n]
            print(key,n,*[f"{k}={r[k]['shift']:.6f}" for k in CONDITIONS])


def run(folder,old):
    hashes = sources()
    import spectrummodel
    import supportmodel
    predictors = ((("helium",),prior.previous.previous.model.pic),
                  (("galena",),prior.previous.model.pic),
                  (prior.NEW,spectrummodel.pic),(NEW,supportmodel.pic))
    data = dict(old,groups=[],sha256=hashes,commit=COMMIT,methods=list(NAMES),gap=GAP)
    for style in STYLES:
        x,p,q,n1,n3 = e.s.st.read(folder,style)
        def v3(rgb):
            a,b,c = rgb
            return c+e.s.st.boost(a,b,c)
        refs = [v3((x,p,q))]+[v3(fake((x,p,q),i)) for i in range(2)]
        for b in old["groups"]:
            if b["style"]!=style:
                continue
            a,u,v,one,three,*ref = [e.s.sub(w,b["phase"]) for w in (x,p,q,n1,n3,*refs)]
            g = observe((a,u,v),dict(X=a,Q=v,N3=three,N1=one),ref,b,predictors,supportmodel.restore)
            data["groups"].append(g)
            print(style,b["phase"],len(b["ids"]),flush=True)
    for key in ("fit","test"):
        data[key] = split(data["groups"],old[key],key=="fit",data["relative"])
    verify(data,old)
    OUT.write_text(json.dumps(data,allow_nan=False,separators=(",",":"))+"\n")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Denetimler açık olmalı")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path,nargs="?")
    args = parser.parse_args()
    old = e.read("energy_spectrum")
    prior.verify(old,e.read("energy_gap"))
    if args.data:
        run(args.data,old)
    else:
        verify(e.read("energy_support"),old)
