"""Ortak stil kısıtlarını, etki yönünü ve kısmi güveni son RGB çıkışında ölç."""
import argparse
import json
import os
from pathlib import Path
import sys
from types import FunctionType

sys.dont_write_bytecode = True
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import gapenergy as previous

e,np = previous.e,previous.np
STYLES = e.s.STYLES
OUT = e.E/"energy_spectrum.json"
COMMIT = "e9016dda4ef342170a84d38bcf12e4da17439bed"
NEW = ("prizm","amber","iris","topaz")
DIMS = dict(zip(NEW,(32,44,32,44),strict=True))
CONTROLS = ("V3","helium","galena")
CHECK = (*CONTROLS,*NEW)
ORDER = ("N1","X","Q")
TARGETS = ("N1","N3")
CONDITIONS = ("full","half_0","half_1")
PINS = {
    "spectrummodel.py":"64af7656c406b2af86959139b9badb1dd9b05623f7991aea3eb700fe6a655bd5",
    "spectrumplan.py":"5d74050f7d77c913e2cc8aae69f0a237cf4a3f816d30d0d5567e64fd5539c37e",
    "spectrumbasis.py":"d29a6fcc9ef32d14188aff2d6b3d35d7d12f106ea8d79c65f655edfcf7a8b497",
    "evidence/spectrumfit.json":"3cbbb58714e62807e88358976b65080aa983bb412adefa2573cf64c9878952a1",
    "rgbprojection.py":"f11b8e2f9873ad43be8a37d021937b4bbd49c5af12bd292e295f513daae150cc",
    "gapenergy.py":"c06bc3e8d5df0bf3a719071365ab9d7476f62d14196fa6d763482397ad216cd3",
    "evidence/energy_gap.json":"6255c2e261e1bd20a9b29594e4dc186b55441f2e9fe8518a6715b663bdd395c2",
    "stylebound.py":"a108c9d6847371c352d831f19e9cc26d659c9dfdeaf7f03494c12ccda46f7de8",
    "evidence/stylebound.json":"8cfc98001c6a0dc50474a805b3701e5517000f0a527a0d1e319319662518b6d8",
}
aggregate = FunctionType(e.aggregate.__code__,{**vars(e),"NAMES":(*previous.NAMES,*NEW)})


def sources():
    if not COMMIT or len(NEW)!=4:
        raise RuntimeError("Adaylar henüz sabitlenmedi")
    hashes = previous.sources()
    for k,h in PINS.items():
        assert e.mat.digest(e.D/k)==h,k
        hashes["odak/"+k] = h
    fit = e.read("spectrumfit")
    assert fit["chosen"]=={"32":"7.46","44":"7.34"} and fit["phase"]==0 and fit["tiles"]==96
    for name,h in fit["inputs"].items():
        path = (e.D/name).resolve()
        assert e.mat.digest(path)==h,name
        hashes[str(path.relative_to(e.ROOT))] = h
    for k in ("spectrumenergy.py","test_spectrumenergy.py"):
        hashes["odak/"+k] = e.mat.digest(e.D/k)
    return hashes


def relative(fit):
    # Yalnız Q satırındaki iki kontrol uzaklığı. Adayın hatası ölçeğe girmez.
    def values(table):
        q = table["methods"]["Q"]
        return np.array([q["N1"],q["X"],q["X"]])
    v = np.stack([values(fit["styles"][s]) for s in STYLES])
    g = values(fit["all"])
    if not (np.isfinite(v)&(v>0)).all():
        raise ValueError("Geçersiz ölçek")
    np.testing.assert_allclose(np.sqrt((v*v).mean(0)),g,atol=1.e-10,rtol=0.)
    return v/g*np.array([e.LIMITS[k] for k in ORDER])


def levels(prior):
    r = relative(prior["fit"])
    doc = e.read("stylebound")
    assert doc["phase"]==0 and doc["tiles"]==96 and doc["styles"]==list(STYLES)
    for row in doc["results"].values():
        np.testing.assert_allclose(r,row["relative"]["limits"],atol=1.e-10,rtol=0.)
    # Sabit kayıttaki ondalıkların son basamağını da koru.
    r = doc["results"]["common"]["relative"]["limits"]
    return {s:dict(zip(ORDER,v,strict=True)) for s,v in zip(STYLES,r,strict=True)}


def margin(row,bounds):
    return {k:(bounds[k]-row[k] if k=="N1" else row[k]-bounds[k]) for k in ORDER}


def cosine(u,v,diff):
    # Ortak başlangıç noktasından iki vektörün tüm kanallardaki iç çarpımı.
    if u==0. or v==0.:
        return None
    c = (u*u+v*v-diff*diff)/(2*u*v)
    assert -1.-1.e-8<=c<=1.+1.e-8
    return float(np.clip(c,-1.,1.))


def alignment(row,baseline):
    a,b = baseline["PX"],baseline["QP"]
    # Q→Y ile P→Q arasındaki açı için Q→P vektörünün yönünü ters çevir.
    rev = cosine(row["Q"],b,row["P"])
    return dict(XY_XP=cosine(row["X"],a,row["P"]),XY_XQ=cosine(row["X"],baseline["QX"],row["Q"]),
                PY_PQ=cosine(row["P"],b,row["Q"]),
                QY_PQ=None if rev is None else -rev,
                QY_QN3=cosine(row["Q"],baseline["N3Q"],row["N3"]))


def baseline(x,p,q,n3):
    return dict(PX=e.s.rms((p-x)*255.),QP=e.s.rms((q-p)*255.),
                QX=e.s.rms((q-x)*255.),N3Q=e.s.rms((n3-q)*255.),
                N3_gradient=e.s.gradient(n3))


def measure(y,targets,p,full):
    if y.shape!=p.shape or not np.isfinite(y).all() or y.min()<0. or y.max()>1.:
        raise ValueError("Geçersiz son çıkış")
    row = e.rms_by_tile(y,targets)
    extra = {k:e.s.rms(np.asarray(v)) for k,v in row.items()}
    extra.update(P=e.s.rms((y-p)*255.),gradient=e.s.gradient(y),
                 shift=e.s.rms((y-full)*255.),
                 changed8=int(np.any(np.rint(y*255.)!=np.rint(full*255.),axis=-1).sum()))
    for key in TARGETS:
        diff = y-targets[key]
        extra[key+"_colour"] = e.s.rms(255.*e.s.chroma(diff))
        extra[key+"_detail"] = e.s.gradient(diff)
    return row,extra


def paired(current,reference):
    out = {}
    for k in TARGETS:
        a,b = np.asarray(current[k]),np.asarray(reference[k])
        assert a.shape==b.shape
        out[k] = dict(worse=int((a*a>b*b+1.e-9).sum()),better=int((b*b>a*a+1.e-9).sum()),
                      delta=e.s.rms(a)-e.s.rms(b))
    return out


def cases(pic,rgb):
    # Güven dışında X,P,Q ve geçmişsiz koşul iki slotta da sabit.
    full = pic(*rgb)
    yield "full",full
    for slot in (0,1):
        yield "half_"+str(slot),pic(*rgb,slot=slot,gap=.5,past=None,usable=False,age=0.,change=-1.)


def observe(rgb,ref,targets,old,model):
    a,p,q = rgb
    for x in rgb:
        x.flags.writeable=False
    scores = dict(old["scores"])
    for n,y in dict(targets,V3=ref).items():
        assert e.rms_by_tile(y,targets)==scores[n]
    extra = {k:{} for k in CONDITIONS}
    row,extra["full"]["V3"] = measure(ref,targets,p,ref)
    assert row==scores["V3"]
    for pic,names in ((previous.previous.model.pic,("helium",)),
                      (previous.model.pic,("galena",)),(model.pic,NEW)):
        for condition,images in cases(pic,rgb):
            if names==NEW:
                assert tuple(images)==NEW
                for plain,guard in zip(NEW[:2],NEW[2:],strict=True):
                    np.testing.assert_array_equal(images[plain],images[guard])
            if condition=="full":
                full = {n:images[n] for n in names}
            for n in names:
                row,extra[condition][n] = measure(images[n],targets,p,full[n])
                if condition=="full":
                    if n in CONTROLS:
                        assert scores[n]==row
                    else:
                        scores[n] = row
    assert extra["full"]["helium"]==extra["full"]["galena"]
    return dict(old,scores=scores,extra=extra,baseline=baseline(a,p,q,targets["N3"]))


def pool(rows):
    assert rows and all(r.keys()==rows[0].keys() for r in rows)
    return {k:sum(r[k] for r in rows) if k=="changed8" else e.s.rms(np.array([r[k] for r in rows]))
            for k in rows[0]}


def table(groups,old,bounds):
    result = aggregate(groups)
    assert result["tiles"]==old["tiles"]
    rows = result["methods"]
    for n,before in old["methods"].items():
        assert all(before[k]==v for k,v in rows[n].items())
        rows[n] = before
    if bounds==e.LIMITS:
        for n in NEW:
            rows[n]["training_bounds"] = e.meets(rows[n])
    base = result["baseline"] = pool([g["baseline"] for g in groups])
    cmp = result["comparison"] = {}
    def flatten(n):
        return {k:[v for g in groups for v in g["scores"][n][k]] for k in TARGETS}
    vectors = {n:flatten(n) for n in CHECK}
    for n in CHECK:
        conditions = CONDITIONS[:1] if n=="V3" else CONDITIONS
        rec = cmp[n] = dict(vs={c:paired(vectors[n],vectors[c]) for c in CONTROLS})
        for k in conditions:
            item = pool([g["extra"][k][n] for g in groups])
            item["alignment"] = alignment(item,base)
            item["margin"] = margin(item,bounds)
            item["met"] = sum(d>=0 for d in item["margin"].values())
            rec[k] = item
        for key in e.FIELDS:
            assert abs(rec["full"][key]-rows[n][key])<1.e-10
        assert rec["vs"]["V3"]["N3"]["worse"]==rows[n]["N3_worse"]
    return result


def split(groups,prior,key,bounds):
    chosen = [g for g in groups if (g["phase"]==0)==(key=="fit")]
    whole = table(chosen,prior[key]["all"],e.LIMITS)
    styles = {s:table([g for g in chosen if g["style"]==s],prior[key]["styles"][s],bounds[s])
              for s in STYLES}
    checks = {n:{k:sum(t["comparison"][n][k]["met"] for t in styles.values())
                 for k in (CONDITIONS[:1] if n=="V3" else CONDITIONS)} for n in CHECK}
    internal = {}
    fit = e.read("spectrumfit")
    for n in NEW:
        dim = str(DIMS[n])
        cap = fit["chosen"][dim]
        goal = float(cap)
        before = fit["history"][dim][cap][-1]
        limits = {s:dict(bounds[s],N1=bounds[s]["N1"]*goal/e.LIMITS["N1"]) for s in STYLES}
        margin_by_style = {s:margin(styles[s]["methods"][n],limits[s]) for s in STYLES}
        passed = sum(v>=0. for m in margin_by_style.values() for v in m.values())
        internal[n] = dict(N1=goal,limits=limits,margin=margin_by_style,met=passed)
        if key=="fit":
            assert before["passed"] and passed==9 and checks[n]["full"]==9
            measured=[[styles[s]["methods"][n][k] for k in fit["columns"]] for s in STYLES]
            np.testing.assert_allclose(measured,before["final"],atol=1.e-9,rtol=0.)
    return dict(all=whole,styles=styles,relative_passes=checks,internal=internal)


def shift(data):
    def diff(train,test):
        return {n:{c:{k:test["comparison"][n]["vs"][c][k]["delta"]-
                         train["comparison"][n]["vs"][c][k]["delta"]
                        for k in TARGETS} for c in CONTROLS} for n in NEW}
    return dict(all=diff(data["fit"]["all"],data["test"]["all"]),
                styles={s:diff(data["fit"]["styles"][s],data["test"]["styles"][s])for s in STYLES})


def verify(data,prior):
    assert data["sha256"]==sources() and data["commit"]==COMMIT
    assert prior==e.read("energy_gap") and data["methods"]==list((*previous.NAMES,*NEW))
    assert data["limits"]==prior["limits"]==e.LIMITS
    assert data["relative"]==levels(prior)
    for k,v in prior.items():
        if k not in ("groups","fit","test","methods","sha256","commit"):
            assert data[k]==v
    assert len(data["groups"])==12
    for g,old in zip(data["groups"],prior["groups"],strict=True):
        assert all(g[k]==v for k,v in old.items() if k!="scores")
        assert all(g["scores"][n]==v for n,v in old["scores"].items())
        assert g["scores"].keys()==old["scores"].keys()|set(NEW)
        for n in NEW:
            assert tuple(g["scores"][n])==e.FIELDS
        for cond in CONDITIONS:
            assert tuple(g["extra"][cond])==(CHECK if cond=="full" else CHECK[1:])
            for n,r in g["extra"][cond].items():
                assert np.isfinite(list(r.values())).all() and min(r.values())>=0.
                assert 0<=r["changed8"]<=32*108**2
                if cond=="full":
                    assert r["shift"]==r["changed8"]==0
                    for k in e.FIELDS:
                        v=np.asarray(g["scores"][n][k])
                        assert v.shape==(32,) and v.min()>=0. and e.s.rms(v)==r[k]
    for key in ("fit","test"):
        assert data[key]==split(data["groups"],prior,key,data["relative"])
        for n in CHECK:
            row=data[key]["all"]["comparison"][n]["full"]
            print(key,n,*[f"{k}={row[k]:.6f}"for k in ("N1","X","Q","N3")],
                  "global",row["met"],"relative",data[key]["relative_passes"][n]["full"])
    assert data["paired_shift"]==shift(data)


def run(folder,prior):
    hashes = sources()
    import spectrummodel
    data = dict(prior,groups=[],commit=COMMIT,sha256=hashes,methods=list((*previous.NAMES,*NEW)),
                relative=levels(prior))
    for style in STYLES:
        x,p,q,one,three = e.s.st.read(folder,style)
        v3 = q+e.s.st.boost(x,p,q)
        for old in prior["groups"]:
            if old["style"]!=style:
                continue
            a,b,c,n1,n3,ref = [e.s.sub(v,old["phase"]) for v in (x,p,q,one,three,v3)]
            targets = dict(X=a,Q=c,N3=n3,N1=n1)
            group = observe((a,b,c),ref,targets,old,spectrummodel)
            data["groups"].append(group)
            print(style,old["phase"],len(old["ids"]),flush=True)
    for key in ("fit","test"):
        data[key] = split(data["groups"],prior,key,data["relative"])
    data["paired_shift"] = shift(data)
    verify(data,prior)
    OUT.write_text(json.dumps(data,allow_nan=False,separators=(",",":"))+"\n")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Denetimler etkin olmalı")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path,nargs="?")
    args=parser.parse_args()
    old=e.read("energy_gap")
    previous.verify(old,e.read("energy_nullspace"))
    if args.data:
        run(args.data,old)
    else:
        verify(e.read("energy_spectrum"),old)
