"""Bant adaylarını sabit görüntüde 17 önceki yöntemle aynı ölçekte karşılaştır."""
import argparse
import json
import os
from pathlib import Path
import sys
from types import FunctionType

sys.dont_write_bytecode = True
if hasattr(os, "sched_getaffinity"):
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
import flowenergy as previous
import bandmodel as band

e = previous.e
NEW = ("sector","canal","ellipse","quartz")
NAMES = (*previous.NAMES,*NEW)
OUT = e.E/"energy_band.json"
COMMIT = "8b0e8a86d326323adbda22205acf3a4b2f613249"
PINS = {
    "bandmodel.py": "ab622f03e9f4cb5712a043373670f9a6085bb934fd7ae0faae618d468053bb96",
    "bandplan.py": "9b2ea04948c1e94439787cab941cbd22c65071e8fafb036de0257741f5308f1d",
    "evidence/bandfit.json": "3f7d15bf2a49464a1a0c46d6ef25015c0bbd968d9cb87041654369dd49dd0316",
    "flowenergy.py": "d78b01ffd086ac9f36833ef04f14bfd56b6d5884d1a11deb8206025f14846701",
    "evidence/energy_flow.json": "9c91ccd37ece1c498831ed08e569c061a65c041ec1acc8c5be27511808d016a8",
}
# Eski hesapla aynı kodu, yalnız yöntem adları genişletilmiş ayrı bir kapsamda kullan.
aggregate = FunctionType(e.aggregate.__code__, {**vars(e), "NAMES":NAMES})


def sources():
    assert len(NAMES) == 21 and tuple(band.plans) == NEW
    hashes = previous.sources()
    for name,h in PINS.items():
        assert e.mat.digest(e.D/name) == h, name
        hashes["odak/"+name] = h
    learn = e.read("bandfit")
    assert learn["phase"] == 0 and learn["tiles"] == 96 and learn["order"] == ["N1","X","Q","N3"]
    assert learn["requirements"] == [7.46,14.03,1.94]
    for name,h in learn["inputs"].items():
        p = (e.D/name).resolve()
        assert e.mat.digest(p) == h, name
        hashes[str(p.relative_to(e.ROOT))] = h
    for name in ("bandenergy.py","evidence/stills_band.json"):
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
            n1 = 7.4 if band.groups[name][1] == "buffer" else 7.46
            row["band_bounds"] = dict(row["training_bounds"], N1=row["N1"] <= n1)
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
                                         band.plans[name]["final"],atol=e.mat.EPS,rtol=0.)
            assert all(row["band_bounds"].values())
    return dict(all=total,styles=styles)


def verify(data, prior):
    assert prior == e.read("energy_flow") and data["flow_groups"] == prior["flow_groups"]
    assert data["sha256"] == sources() and data["commit"] == COMMIT
    assert data["methods"] == list(NAMES) and data["limits"] == prior["limits"] == e.LIMITS
    assert all(data[k]==prior[k] for k in ("scope","strength","numpy","pillow"))
    assert data["band_groups"] == {n:list(plan) for n,plan in band.groups.items()}
    stills = e.read("stills_band")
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
                band_groups={k:list(v) for k,v in band.groups.items()},groups=[])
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
            out = band.pic(a,b,c)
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
    old = e.read("energy_flow")
    previous.verify(old,e.read("energy_tonal"))
    if args.data:
        run(args.data,old)
    else:
        verify(e.read("energy_band"),old)
