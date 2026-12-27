"""Sabit Tonal çıktılarında etki ve uzaklık. Önceki ölçümler yalnız kontroldür."""
import argparse
import json
from pathlib import Path
import sys
from types import FunctionType

sys.dont_write_bytecode = True
import energy as e
import tonalmodel as tonal

NEW = ("timbre", "ochre", "vellum", "agate")
NAMES = (*e.NAMES, *NEW)
OUT = e.E/"energy_tonal.json"
COMMIT = "c32b5a17656081300eb66307333fd354a7e65fb1"
PINS = {
    "energy.py": "1015e2b0a859a4dfc2a87a731bc38d3ef0175492766fe48fdd4c92e8089b66a3",
    "evidence/energy.json": "84deb3cf22ca7f86668fdc3e8f47dba1458c8c8e2cfa1ad377b4f6afbc2ef221",
    "tonalmodel.py": "8c469c32c7161358e4d2660777cb7eb98173769c66b8cec661d75e5d95574343",
    "tonaltrain.py": "b5173defe77a725d1bc0e9ff93b96e095aa2a0460c3dbb2ed67eeb90aeeead4e",
    "evidence/tonalfit.json": "94382f317dde7ef9e8cfcbc5f2a3a98d08869b89585a452788912530344e4275",
    "evidence/tonalanchor.json": "93b82248f741fe7efeca116a16931fa8d733c60531d2ece860137aabfa499e81",
}
# Aynı işlev ve eşikler. Yöntem listesi yalnız bu yerel kopyada genişletilir.
aggregate = FunctionType(e.aggregate.__code__, {**vars(e), "NAMES":NAMES})


def sources():
    assert tuple(tonal.W) == NEW and len(e.NAMES) == 9
    hashes = e.sources()
    for name,h in PINS.items():
        assert e.mat.digest(e.D/name) == h, name
        hashes["odak/"+name] = h
    hashes["odak/tonalenergy.py"] = e.mat.digest(Path(__file__))
    for name in ("tonalfit","tonalanchor"):
        run = e.read(name)
        assert run["phase"] == 0 and run["tiles"] == 96
        assert run["order"] == ["N1","X","Q","N3"]
        assert run["requirements"] == [e.LIMITS[k] for k in run["order"][:3]]
        for p,h in run["inputs"].items():
            assert e.mat.digest(e.D/p) == h, p
            hashes["odak/"+p] = h
    return hashes


def summarize(groups, reference, all_styles):
    answer = aggregate(groups)
    assert answer["tiles"] == reference["tiles"]
    rows = answer["methods"]
    for name,old in reference["methods"].items():
        if all_styles and name in e.JOINT:
            raw = rows[name+"_linear"]
            rows[name]["limit_delta"] = {k:rows[name][k]-raw[k] for k in e.FIELDS}
            rows[name]["training_bounds"] = e.meets(rows[name])
        assert rows[name] == old, name
    for name in NEW:
        if all_styles:
            rows[name]["training_bounds"] = e.meets(rows[name])
        assert tuple(rows[name]["paired"]) == e.FIELDS
    return answer


def split(records, prior, part):
    chosen = [g for g in records if (g["phase"] == 0) == (part == "fit")]
    total = summarize(chosen, prior[part]["all"], True)
    assert total["tiles"] == (96 if part == "fit" else 288)
    if part == "fit":
        for name in NEW:
            row = total["methods"][name]
            e.np.testing.assert_allclose([row[k] for k in ("N1","X","Q","N3")],
                                         tonal.plans[name]["final"], atol=e.mat.EPS, rtol=0.)
            assert all(row["training_bounds"].values())
    styles = {s:summarize([g for g in chosen if g["style"] == s], prior[part]["styles"][s], False)
              for s in e.s.STYLES}
    return dict(all=total, styles=styles)


def verify(result):
    prior = e.read("energy")
    assert result["sha256"] == sources() and result["commit"] == COMMIT
    assert prior["sha256"] == e.sources()
    assert result["methods"] == list(NAMES) and result["limits"] == e.LIMITS
    assert len(result["groups"]) == 12
    for g,old in zip(result["groups"], prior["groups"], strict=True):
        assert all(g[k] == old[k] for k in ("style","phase","ids"))
        scores = g["scores"]
        assert scores.keys() == old["scores"].keys() | set(NEW)
        assert all(scores[name] == row for name,row in old["scores"].items())
        for name in NEW:
            assert tuple(scores[name]) == e.FIELDS
            for v in scores[name].values():
                assert len(v) == 32 and e.np.isfinite(v).all() and min(v) >= 0.
    for part in ("fit","test"):
        assert result[part] == split(result["groups"], prior, part)
        rows = result[part]["all"]["methods"]
        for name in ("V3",*NEW):
            print(part, name, *[f"{k}={rows[name][k]:.6f}" for k in e.FIELDS])


def measure(folder):
    pins = sources()
    prior = e.read("energy")
    # energy.run yalnız bellekte hesaplar. Eski dosyaya yazan ana program çağrılmaz.
    result = e.run(folder)
    result["methods"] = list(result["methods"])
    assert result == prior, "Eski dokuz yöntem ve tanı kayıtları eşleşmedi"
    result.update(commit=COMMIT, sha256=pins, methods=list(NAMES))
    for style in e.s.STYLES:
        x,p,q,n1,n3 = e.s.st.read(folder, style)
        for g in result["groups"]:
            if g["style"] != style:
                continue
            a,b,c,one,three = [e.s.sub(v, g["phase"]) for v in (x,p,q,n1,n3)]
            for v in (a,b,c):
                v.flags.writeable = False
            outputs = tonal.pic(a,b,c)
            assert tuple(outputs) == NEW
            targets = dict(X=a, Q=c, N3=three, N1=one)
            for key,y in targets.items():
                assert e.rms_by_tile(y, targets) == g["scores"][key]
            for name,y in outputs.items():
                assert y.min() >= -1.e-12 and y.max() <= 1.+1.e-12
                g["scores"][name] = e.rms_by_tile(y, targets)
        print(style, "Tonal", flush=True)
    for part in ("fit","test"):
        result[part] = split(result["groups"], prior, part)
    verify(result)
    OUT.write_text(json.dumps(result, allow_nan=False, separators=(",",":"))+"\n")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Python -O ile denetimler kapatılamaz")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, nargs="?")
    args = parser.parse_args()
    if args.data:
        measure(args.data)
    else:
        verify(e.read("energy_tonal"))
