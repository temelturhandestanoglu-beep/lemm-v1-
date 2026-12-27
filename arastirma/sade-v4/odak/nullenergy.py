"""Sıfır uzayı adaylarını sabit görüntüde önceki 21 yöntemle aynı ölçekte karşılaştır."""
import argparse
import json
import os
from pathlib import Path
import sys
from types import FunctionType

sys.dont_write_bytecode = True
if hasattr(os, "sched_getaffinity"):
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
import bandenergy as previous
import nullmodel as model

e = previous.e
NEW = ("basalt","lumen","helium","horizon")
NAMES = (*previous.NAMES,*NEW)
OUT = e.E/"energy_nullspace.json"
COMMIT = "ffeb2d848aae3155ea30bd37735bfd457944aa6a"
PINS = {
    "nullmodel.py": "f4ce22b80915c12733de5bef3ce6e01888bbed299894b25620b846986dfd78c9",
    "nullplan.py": "a16454630d44a7a2a9df982601b00f886e1458527e2ca3a953d1d62e289c5cea",
    "evidence/sensitivity.json": "c3a5f088fdbba4c5cc0d52968471cb3f29c90c1f75b43e78c26f356edb21cc59",
    "bandenergy.py": "1cf64efc43b476694a258cf96ba62561a01dfe770a399a786f2450b199425861",
    "evidence/energy_band.json": "8e8979f861a3ea5fba1d712bf10d25e6b77ff302dbeadf4d2f44f4d58ec32040",
}
# Eski hesapla aynı kodu, yalnız yöntem adları genişletilmiş ayrı bir kapsamda kullan.
aggregate = FunctionType(e.aggregate.__code__, {**vars(e), "NAMES":NAMES})


def sources():
    assert len(NAMES) == 25 and tuple(model.plans) == NEW
    hashes = previous.sources()
    for name,h in PINS.items():
        assert e.mat.digest(e.D/name) == h, name
        hashes["odak/"+name] = h
    learn = e.read("sensitivity")
    assert learn["phase"] == 0 and learn["tiles"] == 96 and learn["order"] == ["N1","X","Q","N3"]
    assert model.dims == dict(zip(NEW,(20,24,28,32),strict=True))
    for name,j in model.dims.items():
        plan = learn["modes"]["mixed"]["fits"][str(j)][-1]
        assert plan["passed"] and model.plans[name] == plan
        assert plan["sensitivity"][0] == 0.
    for name,h in learn["inputs"].items():
        p = (e.D/name).resolve()
        assert e.mat.digest(p) == h, name
        hashes[str(p.relative_to(e.ROOT))] = h
    for name in ("nullenergy.py","evidence/stills_nullspace.json"):
        hashes["odak/"+name] = e.mat.digest(e.D/name)
    return hashes


def summarise(groups, old, complete):
    table = aggregate(groups)
    assert table["tiles"] == old["tiles"]
    rows = table["methods"]
    # Önceki yöntemlerin ek sınır kayıtlarını yalnız ana ölçüler eşleşince taşı.
    for name,before in old["methods"].items():
        row = rows[name]
        assert all(before[k] == v for k,v in row.items()), name
        rows[name] = before
    if complete:
        for name in NEW:
            row = rows[name]
            row["training_bounds"] = e.meets(row)
    return table


def split(groups, prior, key):
    train = key == "fit"
    chosen = [g for g in groups if (g["phase"] == 0) == train]
    total = summarise(chosen, prior[key]["all"], True)
    assert total["tiles"] == (96 if train else 288)
    styles = {s:summarise([g for g in chosen if g["style"] == s], prior[key]["styles"][s], False)
              for s in e.s.STYLES}
    if train:
        for name in NEW:
            row = total["methods"][name]
            e.np.testing.assert_allclose([row[k] for k in ("N1","X","Q","N3")],
                                         model.plans[name]["final"],atol=e.mat.EPS,rtol=0.)
            assert all(row["training_bounds"].values())
    return dict(all=total,styles=styles)


def verify(data, prior):
    assert prior == e.read("energy_band") and data["band_groups"] == prior["band_groups"]
    assert data["sha256"] == sources() and data["commit"] == COMMIT
    assert data["methods"] == list(NAMES) and data["limits"] == prior["limits"] == e.LIMITS
    assert all(data[k]==prior[k] for k in ("scope","strength","numpy","pillow","flow_groups"))
    assert data["null_groups"] == {n:list(plan) for n,plan in model.groups.items()}
    stills = e.read("stills_nullspace")
    assert len(data["groups"]) == 12
    for g,old in zip(data["groups"],prior["groups"],strict=True):
        assert all(g[k] == old[k] for k in ("style","phase","ids"))
        assert g["scores"].keys() == old["scores"].keys() | set(NEW)
        assert all(g["scores"][name] == row for name,row in old["scores"].items())
        ref = stills["groups"][g["style"]][str(g["phase"])]
        assert ref["ids"] == g["ids"]
        for name in NEW:
            row = g["scores"][name]
            assert tuple(row) == e.FIELDS
            assert all(len(v)==32 and e.np.isfinite(v).all() and min(v)>=0. for v in row.values())
            assert row["N3"] == ref["rows"][name]["tile_N3"]
            assert abs(e.s.rms(e.np.asarray(row["N1"]))-ref["rows"][name]["N1"]) < e.mat.EPS
    for part in ("fit","test"):
        assert data[part] == split(data["groups"],prior,part)
        for name in ("V3",*NEW):
            row = data[part]["all"]["methods"][name]
            assert row["N3_worse"] == stills[part][name]["worse"]
            assert all(abs(row[k]-stills[part][name][k]) < e.mat.EPS for k in ("N1","N3"))
            print(part,name,*[f"{k}={row[k]:.6f}" for k in e.FIELDS])


def run(folder, prior):
    data = dict(prior)
    data.update(sha256=sources(), commit=COMMIT, methods=list(NAMES),
                null_groups={k:list(v) for k,v in model.groups.items()},groups=[])
    assert data["numpy"] == e.np.__version__ and data["pillow"] == e.PIL.__version__
    for style in e.s.STYLES:
        x,p,q,one,three = e.s.st.read(folder,style)
        v3 = q+e.s.st.boost(x,p,q)
        for old in prior["groups"]:
            if old["style"] != style:
                continue
            a,b,c,n1,n3,ref = [e.s.sub(v,old["phase"]) for v in (x,p,q,one,three,v3)]
            for v in (a,b,c):
                v.flags.writeable = False
            targets = dict(X=a,Q=c,N3=n3,N1=n1)
            scores = dict(old["scores"])
            # İki etki, iki hedef ve V3 bölge bölge bağımsız tekrar ölçülür.
            for name,z in dict(targets,V3=ref).items():
                assert e.rms_by_tile(z,targets) == scores[name], (style,old["phase"],name)
            out = model.pic(a,b,c)
            assert tuple(out) == NEW
            for name,y in out.items():
                assert 0. <= y.min() and y.max() <= 1.
                scores[name] = e.rms_by_tile(y,targets)
            data["groups"].append(dict(old,scores=scores))
        print(style, "128", flush=True)
    for key in ("fit","test"):
        data[key] = split(data["groups"],prior,key)
    verify(data,prior)
    OUT.write_text(json.dumps(data, allow_nan=False, separators=(",",":"))+"\n")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Denetimler etkin olmalı")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, nargs="?")
    args = parser.parse_args()
    old = e.read("energy_band")
    previous.verify(old,e.read("energy_flow"))
    if args.data:
        run(args.data,old)
    else:
        verify(e.read("energy_nullspace"),old)
