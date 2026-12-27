"""Audit the held-out CPU results, reproduce tables and optionally replay specific cases."""
import sys
sys.dont_write_bytecode = True
import json
import argparse
import unseen as test
from unseen import u
import numpy as np


def audit(doc):
    assert doc["sha256"] == test.pins()
    assert doc["geometry"] == u.check() == test.INPUTS
    cases, groups = doc["cases"], doc["groups"]
    assert len(cases) == 120 and len(groups) == 20 and doc["names"] == test.NAMES
    assert sum(r["frames"] for r in cases.values()) == doc["frames"] == 4720
    assert len({r["inputs"] for r in cases.values()}) == len(cases)
    for name, rec in groups.items():
        code, scene, guide = name.split("/")
        assert code in ("fp16_rgb8","raw")
        rows = [r for k,r in cases.items() if k.startswith(scene+"/") and k.endswith("/"+guide)]
        assert len(rows) == 12
        assert rec["target"]["all"]["n"] == sum(r["frames"]-u.WARM for r in rows)*u.CORE.sum()
        assert rec["target"]["centre_stop"]["n"] == 4*sum(hz//8 for hz in u.RATES)
        for scope in ("target","paired"):
            for stage, z in rec[scope].items():
                assert z["n"] > 0 and 0 <= z["patches"] <= z["n"] and 0 <= z["steps"] <= z["n"]
                assert len(z["mae"]) == len(doc["names"]) and z["new_area"][0] == 0
                assert z["new_step"][0] == z["new_colour"][0] == 0
                if code == "fp16_rgb8" and stage in ("all","stopped","centre","age0"):
                    agg = [r["summary"][scope][stage] for r in rows]
                    mae = sum(r["n"]*np.array(r["mae"]) for r in agg)/z["n"]
                    np.testing.assert_allclose(mae,z["mae"],rtol=0.,atol=u.EPS)
                    np.testing.assert_array_equal(np.max([r["peak"] for r in agg],axis=0),
                                                  np.array(z["pixel"])[:,0])
                for metric in ("pixel","patch","step","colour"):
                    for j,(d,a,b,i,t,x,y) in enumerate(z.get(metric+"_growth", [])):
                        key = list(cases)[i]
                        assert key.startswith(scene+"/") and key.endswith("/"+guide)
                        assert u.CORE[y,x] and u.WARM <= t < cases[key]["frames"]
                        assert abs(d-(b-a)) < u.EPS and b <= z[metric][j][0]+u.EPS
    return True


def replay(doc, key):
    case = doc["cases"][key]
    index = list(doc["cases"]).index(key)
    scene,hz,op,phase,guide = key.split("/")
    frames,mv,layout = u.draw(scene,int(hz))
    rec = test.measure(frames,mv[guide],layout,op,int(phase),test.static(op),index,{},scene,guide)
    assert case == rec


def table(labels, rows):
    def line(fields):
        return "| "+" | ".join(str(x) for x in fields)+" |"
    return "\n".join([line(labels),line(["---"]+["---:"]*(len(labels)-1)), *(line(r) for r in rows)])


def fixed(x):
    return f"{x:.4f}".replace(".",",")


def tables(doc):
    data = {k:v for k,v in doc["groups"].items() if k.startswith("fp16_rgb8/")}
    cases = doc["cases"]
    def mean(region, stage, field="mae", scene=None):
        rows = [r[region][stage] for k,r in data.items() if scene is None or k.split("/")[1] == scene]
        w = "steps" if field == "delta" else "n"
        return sum(r[w]*np.array(r[field]) for r in rows)/sum(r[w] for r in rows)
    def worse(scope, stage, field="mae"):
        z = np.array([row["summary"][scope][stage][field] for row in cases.values()])
        return (z > z[:,:1]+u.EPS).sum(0)
    full = [mean("target","all"),mean("target","all","delta"),mean("target","all","rg"),
            mean("target","all","bg"),mean("target","all","luma"),mean("target","all","colour_loss")]
    stop = [mean("target",k) for k in ("moving","halt","stopped","partial_stop","resume")]
    centres = [mean("target","centre_stop",scene=s) for s in u.SCENES]
    ages = [mean("paired","age"+str(i)) for i in range(7)]
    alerts = [sum(np.array(r["paired"]["all"][k]) for r in data.values())
              for k in ("new_area","new_step","new_colour")]
    failed = [worse("target","all"), worse("target","all","delta"), worse("target","stopped"),
              worse("target","centre"), worse("paired","age0")]
    totals, pauses, fixed_point, traces, failures, locations = [], [], [], [], [], []
    for i,label in enumerate(doc["names"]):
        label = label.replace("centre_","Merkez · ")
        totals.append([label, *(fixed(x[i]) for x in full)])
        pauses.append([label, *(fixed(x[i]) for x in stop)])
        fixed_point.append([label, *(fixed(x[i]) for x in centres)])
        traces.append([label, *(fixed(x[i]) for x in ages)])
        failures.append([label, *(x[i] for x in failed+alerts)])
        if i < 5:
            continue
        for metric in ("pixel","patch"):
            peak = max((r["target"]["all"][metric+"_growth"][i] for r in data.values()), key=lambda p:p[0])
            d,a,b,n,t,x,y = peak
            locations.append([label, "1 × 1" if metric == "pixel" else "5 × 5",
                              "`"+list(cases)[n]+"`",t,f"{x}, {y}",fixed(a),fixed(b),fixed(d)])
    return [table(["Yöntem","RGB","Değişim","R−G","B−G","Y","Renk kaybı"],totals),
            table(["Yöntem","Hareket","Durma anı","Duruş","Kısmi duruş","Yeniden hareket"],pauses),
            table(["Yöntem","Yarık","Aynı merkez","Farklı merkez","Gölge"],fixed_point),
            table(["Yöntem","Açılma","+1","+2","+3","+4","+5","+6"],traces),
            table(["Yöntem","RGB","Değişim","Duruş","Merkez","Açılma","Yeni alan","Yeni adım","Yeni renk"],failures),
            table(["Yöntem","Pencere","Koşul","Kare","x, y","V3","Hata","Artış"],locations)]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--show", action="store_true")
    args = parser.parse_args()
    doc = json.loads(test.RECORD.read_text())
    assert audit(doc)
    for key in args.case:
        replay(doc,key)
    output = tables(doc)
    if args.show:
        print("\n\n".join(output))
    else:
        report = (u.D/"UNSEEN.md").read_text()
        assert all(t in report for t in output)
        print("UNSEEN.md eşleşti.")
