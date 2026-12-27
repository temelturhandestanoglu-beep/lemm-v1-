"""Flow adaylarını sabit görüntüde 13 önceki yöntemle aynı ölçekte karşılaştır."""
import argparse
import json
import os
from pathlib import Path
import sys
from types import FunctionType

sys.dont_write_bytecode = True
if hasattr(os, "sched_getaffinity"):
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
import tonalenergy as previous
import flowmodel as flow

e = previous.e
NEW = ("drift","traverse","axial","margin")
NAMES = (*previous.NAMES,*NEW)
OUT = e.E/"energy_flow.json"
COMMIT = "8b1b1996a28a49fc369fa277d0fa9e44eb72375a"
PINS = {
    "flowmodel.py": "302cbe51eec41dd90320106c81a4274c013fc74ace295cdd288d508f519c7093",
    "evidence/agreementfit.json": "92a94ed60afa737d62bc0d58c5e2e7816633101b83b239c387710ee5e685efd8",
    "tonalenergy.py": "016920616e0bfaec4fedb63bacacdbd6b2a9312093d3cfeb14c885f28bce76df",
    "evidence/energy_tonal.json": "55ce402fae52a1db9bb41ae462cd405ead54a2858f19fe380a6fe3b1cd2f1fda",
}
# Eski hesapla aynı kodu, yalnız yöntem adları genişletilmiş ayrı bir kapsamda kullan.
aggregate = FunctionType(e.aggregate.__code__, {**vars(e), "NAMES":NAMES})


def sources():
    assert len(NAMES) == 17 and tuple(flow.plans) == NEW
    hashes = previous.sources()
    for name,h in PINS.items():
        assert e.mat.digest(e.D/name) == h, name
        hashes["odak/"+name] = h
    learn = e.read("agreementfit")
    assert learn["phase"] == 0 and learn["tiles"] == 96 and learn["order"] == ["N1","X","Q","N3"]
    assert learn["requirements"] == [7.46,14.03,1.94]
    for name,h in learn["inputs"].items():
        p = (e.D/name).resolve()
        assert e.mat.digest(p) == h, name
        hashes[str(p.relative_to(e.ROOT))] = h
    for name in ("flowenergy.py","evidence/stills_flow.json"):
        hashes["odak/"+name] = e.mat.digest(e.D/name)
    return hashes


def summarise(groups, old, complete):
    table = aggregate(groups)
    assert table["tiles"] == old["tiles"]
    rows = table["methods"]
    if complete:
        for name in (*e.JOINT,*previous.NEW,*NEW):
            row = rows[name]
            row["training_bounds"] = e.meets(row)
            if name in e.JOINT:
                row["limit_delta"] = {k:row[k]-rows[name+"_linear"][k] for k in e.FIELDS}
            if name in NEW:
                n1 = 7.36 if flow.groups[name][1] == "reserve" else 7.46
                row["flow_bounds"] = dict(row["training_bounds"], N1=row["N1"] <= n1)
    for name,before in old["methods"].items():
        assert rows[name] == before, name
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
                                         flow.plans[name]["final"],atol=e.mat.EPS,rtol=0.)
            assert all(row["flow_bounds"].values())
    return dict(all=total,styles=styles)


def verify(data, prior):
    assert data["sha256"] == sources() and data["commit"] == COMMIT
    assert data["methods"] == list(NAMES) and data["limits"] == prior["limits"] == e.LIMITS
    assert data["flow_groups"] == {n:list(plan) for n,plan in flow.groups.items()}
    stills = e.read("stills_flow")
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
                flow_groups={k:list(v) for k,v in flow.groups.items()},groups=[])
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
            out = flow.pic(a,b,c)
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
    old = e.read("energy_tonal")
    previous.verify(old)
    if args.data:
        run(args.data,old)
    else:
        verify(e.read("energy_flow"),old)
