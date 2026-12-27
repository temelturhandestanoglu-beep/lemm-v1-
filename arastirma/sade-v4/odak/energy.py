"""Dondurulmuş sabit görüntü modellerinin sınırlama sonrası etkisi. Eğitim yapmaz."""
import argparse
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[variable] = "1"
import numpy as np
import PIL
import material as mat
import jointmodel

D, E, ROOT, s = mat.D, mat.E, mat.ROOT, mat.stills
JOINT = ("plane", "facet", "rivet", "relief")
NAMES = (*mat.CONTROL, *JOINT)
FIELDS = ("X", "Q", "N3", "N1")
LIMITS = dict(X=14.03, Q=1.94, N1=7.46)


def sources():
    files = [D/f for f in ("energy.py", "jointfit.py", "jointsolve.py", "jointmodel.py")]
    files += [E/(k+".json") for k in ("jointweights", "jointmoments", "material")]
    return {**mat.sources([]), **{str(p.relative_to(ROOT)):mat.digest(p) for p in files}}


def read(name):
    return json.loads((E/(name+".json")).read_text())


def rms_by_tile(image, targets):
    if image.shape != (32, 108, 108, 3) or not np.isfinite(image).all():
        raise ValueError("Geçersiz çıktı")
    return {key:np.sqrt(np.mean(((image-target)*255.)**2, axis=(1,2,3))).tolist()
            for key,target in targets.items()}


def meets(row):
    return {k:bool(row[k] <= v if k=="N1" else row[k] >= v) for k,v in LIMITS.items()}


def linear(a,b,c,images):
    # Geçmiş yokken katkı yalnız dondurulmuş 12 katsayıdan gelir.
    basis = jointmodel.terms(a,b,c)
    for method in JOINT:
        weights = jointmodel.W[method]["weights"]
        step = sum(w*f for w,f in zip(weights,basis,strict=True) if w)
        np.testing.assert_array_equal(c+jointmodel.limit(c,step),images[method])
        yield method,c+step


def aggregate(groups):
    labels = [f"{g['style']}/{i}" for g in groups for i in g["ids"]]
    assert len(labels)==len(set(labels))
    def values(name):
        return {k:np.asarray([r for g in groups for r in g["scores"][name][k]]) for k in FIELDS}
    ref = values("V3")
    rows = {}
    for name in groups[0]["scores"]:
        vals = values(name)
        z = rows[name] = {k:s.rms(v) for k,v in vals.items()}
        if name not in NAMES:
            continue
        z["delta_V3"] = {k:z[k]-rows["V3"][k] for k in FIELDS}
        z["paired"] = {}
        for k in FIELDS:
            delta = vals[k]-ref[k]
            lo,hi = int(delta.argmin()),int(delta.argmax())
            z["paired"][k] = dict(lower=int((delta<0.).sum()), higher=int((delta>0.).sum()),
                smallest_delta=float(delta[lo]), smallest_at=labels[lo],
                largest_delta=float(delta[hi]), largest_at=labels[hi])
        # Kayıtlı N3 bölge ölçüsündeki aynı MSE toleransı.
        z["N3_worse"] = int((vals["N3"]**2>ref["N3"]**2+1.e-9).sum())
        z["N3_lower_and_Q_lower"] = int(((vals["Q"]<ref["Q"]) & (vals["N3"]<ref["N3"])).sum())
    return dict(tiles=len(labels),methods=rows)


def verify_tile_controls(g,archives,material):
    style,phase = g["style"],g["phase"]
    for name,record in mat.CONTROL.items():
        old = archives[record]["groups"][style][str(phase)]
        assert old["ids"] == g["ids"]
        for k in ("N3","N1"):
            vals = g["scores"][name][k]
            assert abs(s.rms(np.asarray(vals))-old["rows"][name][k]) < mat.EPS
            if k=="N3":
                np.testing.assert_allclose(vals,old["rows"][name]["tile_N3"],rtol=0.,atol=mat.EPS)
            if phase:
                entry, = (r for r in material["targets"][k]["groups"]
                          if r["style"]==style and r["phase"]==phase)
                assert entry["ids"]==g["ids"]
                np.testing.assert_allclose(vals,entry["scores"][name]["rgb"],rtol=0.,atol=mat.EPS)


def run(data):
    if not __debug__:
        raise RuntimeError("Denetimler açık olmalı")
    hashes = sources()
    weights,moments = read("jointweights"),read("jointmoments")
    assert weights["weights"]==jointmodel.W and tuple(jointmodel.W)==JOINT
    assert moments["tiles"]==96 and moments["phase"]==0
    for root,doc in ((D,weights),(ROOT,moments)):
        for path,h in doc["inputs"].items():
            assert mat.digest(root/path)==h
    archives = {name:read(name) for name in set(mat.CONTROL.values())}
    material = read("material")
    functions,extras = mat.modules([])
    assert not extras
    i,j = np.indices((8,16))
    phases = (j+2*i)%4
    groups = []
    for style in s.STYLES:
        # st.read bütün giriş JPEG'lerini pins.json ile eşler.
        x,p,q,n1,n3 = s.st.read(data,style)
        v3 = q+s.st.boost(x,p,q)
        ap,ax = s.around(p-x),s.around(x)
        second = np.broadcast_to(s.axis.support(x),x.shape)
        for phase in (0,*mat.PHASES):
            ids = (16*i+j)[phases==phase].tolist()
            a,b,c,ref,n,m,support = [s.sub(v,phase) for v in (x,p,q,v3,ap,ax,second)]
            for v in (a,b,c):
                v.flags.writeable=False
            shield = s.axis.pic(a,b,c,n,m,second=support[...,:1])["shield"]
            images = mat.predict((a,b,c),dict(V3=ref,shield=shield),functions,[jointmodel.pic])
            assert tuple(images)==NAMES
            assert all(y.min()>=-1.e-12 and y.max()<=1.+1.e-12 for y in images.values())
            # Hiçbir aday N1, N3 veya V3 çıktısını almaz.
            targets = dict(X=a,Q=c,N3=s.sub(n3,phase),N1=s.sub(n1,phase))
            scores = {name:rms_by_tile(y,targets) for name,y in images.items()}
            for name,y in linear(a,b,c,images):
                scores[name+"_linear"] = rms_by_tile(y,targets)
            # X ve Q için sıfır uzaklıklar, N1 ve N3 için etki karşılaştırması.
            for name,y in targets.items():
                scores[name] = rms_by_tile(y,targets)
                assert not any(scores[name][name])
            g = dict(style=style,phase=phase,ids=ids,scores=scores)
            verify_tile_controls(g,archives,material)
            groups.append(g)
        print(style,"128",flush=True)

    report = dict(scope="Static JPEG, CPU NumPy, final floating-point RGB in 8-bit code units",
                  strength=3.,numpy=np.__version__,pillow=PIL.__version__,sha256=hashes,
                  limits=LIMITS,methods=NAMES,groups=groups)
    for style in s.STYLES:
        assert sorted(v for g in groups if g["style"]==style for v in g["ids"])==list(range(128))
    for part,train in (("fit",True),("test",False)):
        chosen = [g for g in groups if (g["phase"]==0)==train]
        styles = {k:aggregate([g for g in chosen if g["style"]==k]) for k in s.STYLES}
        total = aggregate(chosen)
        assert total["tiles"]==(96 if train else 288)
        assert all(group["tiles"]*3==total["tiles"] for group in styles.values())
        report[part] = dict(all=total,styles=styles)
        rows = total["methods"]
        for name,record in mat.CONTROL.items():
            old = archives[record][part][name]
            assert all(abs(rows[name][k]-old[k])<mat.EPS for k in ("N3","N1"))
            assert rows[name]["N3_worse"]==old["worse"]
        for name in JOINT:
            raw = rows[name+"_linear"]
            if train:
                np.testing.assert_allclose([raw[k] for k in ("N1","N3","X","Q")],
                    jointmodel.W[name]["rms"],rtol=0.,atol=mat.EPS)
                assert all(meets(raw).values())
            rows[name]["limit_delta"] = {k:rows[name][k]-raw[k] for k in FIELDS}
            rows[name]["training_bounds"] = meets(rows[name])
        print(part,[(k,*[round(rows[k][v],6) for v in FIELDS]) for k in NAMES],flush=True)
    assert sources()==hashes
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data",type=Path)
    result=run(parser.parse_args().data)
    (E/"energy.json").write_text(json.dumps(result,allow_nan=False,separators=(",",":"))+"\n")
