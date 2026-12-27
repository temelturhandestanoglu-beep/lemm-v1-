"""Verify the saved surface controls, group counts, case references and CPU tables."""
import sys
sys.dont_write_bytecode = True
import json
from pathlib import Path
import surface as s
import numpy as np

D = s.D
SAMPLES = ("surface_controls", "surface_jointfit", "surface_change")


def read(name):
    return json.loads((D/"evidence"/(name+".json")).read_text())


def verify(doc, base):
    assert doc["sha256"] == s.sources()
    assert doc["names"][:5] == list(s.CONTROLS)
    assert all(s.blind.sha(D/p) == h for p, h in doc["modules"].items())
    cases, groups = doc["cases"], doc["groups"]
    assert list(cases) == list(base["cases"]) and len(cases) == 240
    assert doc["frames"] == sum(r.get("frames", 0) for r in cases.values())
    assert sum("alias" in r for r in cases.values()) == 64
    assert len(groups) == 22
    count = len(doc["names"])
    # Verify coverage and the compressed summaries against independent condition totals.
    actual = {}
    for key, row in cases.items():
        scene, hz, op, phase, guide = key.split("/")
        if "alias" in row:
            assert row == base["cases"][key]
            assert scene in ("light", "shadow") and guide in ("late", "missing")
            assert row["alias"] == "/".join((scene, hz, op, phase, "true"))
            continue
        actual.setdefault(scene+"/"+guide, []).append(row)
        assert all(row[k] == base["cases"][key][k] for k in ("inputs", "controls", "frames", "truth"))
        n = (row["frames"]-s.WARM)*s.CORE.sum()
        assert n == sum(t["n"] for t in row["truth"].values())
        assert row["frames"] == s.WARM + 2*int(hz)//5 + 4*int(hz)//15 + s.TAIL
        if guide == "true":
            assert all(t["wrong"] == 0 for t in row["truth"].values())
        else:
            assert sum(t["wrong"] for t in row["truth"].values()) > 0
        if scene in ("light", "shadow"):
            assert not row["truth"]["changed"]["n"]
        else:
            assert row["truth"]["changed"]["n"]
        s.metrics.verify(base["cases"][key]["summary"], row["summary"])
    assert len(actual) == 11
    for key, subset in actual.items():
        assert len(subset) == 16
        record = groups["fp16_rgb8/"+key]
        for scope in ("paired", "target"):
            for name in ("age0", "all", "stopped", "centre"):
                rows = [r["summary"][scope][name] for r in subset]
                merged = record[scope][name]
                assert merged["n"] == sum(r["n"] for r in rows)
                mae = sum(r["n"]*np.array(r["mae"]) for r in rows)/merged["n"]
                np.testing.assert_allclose(mae, merged["mae"], rtol=0., atol=1.e-10)
                peaks = np.max([r["peak"] for r in rows], axis=0)
                np.testing.assert_array_equal(peaks, np.array(merged["pixel"])[:, 0])
        for code in ("fp16_rgb8", "raw"):
            data = groups[code+"/"+key]
            for scope in ("paired", "target"):
                for i in range(7):
                    assert data[scope]["centre_age"+str(i)]["n"] == 16*8
                for name, row in data[scope].items():
                    assert row["n"] > 0 and row["steps"] <= row["n"] and row["patches"] <= row["n"]
                    assert row["new_step"][0] == row["new_area"][0] == row["new_colour"][0] == 0
                    assert len(row["mae"]) == count
                    for field in ("pixel", "step", "colour", "patch"):
                        for method, point in enumerate(row.get(field+"_growth", [])):
                            delta, v3, val, index, frame, x, y = point
                            case = list(cases)[index]
                            assert abs(delta-(val-v3)) <= s.EPS and case.startswith(key.split("/")[0]+"/")
                            assert case.endswith("/"+key.split("/")[1]) and "alias" not in cases[case]
                            assert s.CORE[y, x] and s.WARM <= frame < cases[case]["frames"]
                            assert val <= row[field][method][0]+s.EPS
    if doc is not base:
        s.metrics.verify(base["groups"], groups)


def table(labels, rows):
    def line(fields):
        return "| " + " | ".join(str(x) for x in fields) + " |"
    return "\n".join([line(labels), line(["---"]+["---:"]*(len(labels)-1)), *(line(r) for r in rows)])


def fixed(z):
    return f"{z:.4f}".replace(".", ",")


def selected(doc):
    return [x for k,x in doc["groups"].items() if k.startswith("fp16_rgb8/")]


def mean(rows, k, n="n"):
    return sum(r[n]*np.array(r[k]) for r in rows if r[n])/sum(r[n] for r in rows)


def totals(doc):
    groups = selected(doc)
    whole = [r["target"]["all"] for r in groups]
    paired = [r["paired"]["all"] for r in groups]
    first = [r["paired"]["age0"] for r in groups]
    stop = [r["target"]["stopped"] for r in groups]
    edge = [r["edge_all"] for r in groups]
    values = [mean(whole, "mae"), mean(whole, "delta", "steps"), mean(stop, "delta", "steps"),
              mean(first, "mae"), mean(whole, "rg"), mean(whole, "bg"), mean(whole, "luma"),
              mean(whole, "colour_loss"),
              mean([r["inside"] for r in edge], "high")+mean([r["inside"] for r in edge], "low"),
              mean([r["outside"] for r in edge], "high")+mean([r["outside"] for r in edge], "low"),
              mean([r["edge"] for r in edge], "contrast_loss")]
    counts = [sum(np.array(r[k]) for r in paired) for k in ("new_area", "new_step", "new_colour")]
    return np.stack(values, axis=1), np.stack(counts, axis=1)


def tables(docs):
    rows, colours, peaks, stages, ages, centres = [], [], [], [], [], []
    regressions = []
    truth = []
    for guide in s.GUIDES:
        for status in ("same", "changed"):
            samples = [r["truth"][status] for key,r in docs[0]["cases"].items()
                       if key.split("/")[0] in s.MATERIAL and key.endswith("/"+guide)]
            n = sum(r["n"] for r in samples)
            truth.append([guide, status, n, sum(r["wrong"] for r in samples),
                          *(fixed(sum(r[k]*r["n"] for r in samples)/n) for k in ("fresh", "own", "other"))])
    for kind, doc in zip(("Kontrol", "10", "Merkez"), docs):
        scores, counts = totals(doc)
        groups = selected(doc)
        stages_rgb = [mean([r["target"][k] for r in groups], "mae")
                      for k in ("first", "forward", "moving", "stopped", "reverse", "all")]
        ages_paired = [mean([r["paired"]["age"+str(i)] for r in groups], "mae") for i in range(7)]
        stable_centre = [mean([r["target"]["centre"] for k, r in doc["groups"].items()
                               if k.startswith("fp16_rgb8/"+scene+"/")], "mae") for scene in s.SCENES]
        def worse(scope, region, field):
            z = np.array([r["summary"][scope][region][field] for r in doc["cases"].values() if "alias" not in r])
            assert z.shape == (176, len(doc["names"]))
            return (z > z[:, :1]+s.EPS).sum(0)
        losses = [worse("target", "all", "mae"), worse("target", "all", "delta"),
                  worse("target", "stopped", "mae"), worse("target", "stopped", "delta"),
                  worse("target", "centre", "mae"), worse("paired", "age0", "mae")]
        methods = doc["names"]
        keys = list(doc["cases"])
        for j, name in enumerate(methods):
            if (j < 5) != (kind == "Kontrol"):
                continue
            model = (kind+" · " if j >= 5 else "")+name
            rows.append([model, *map(fixed, scores[j, :4]), *counts[j]])
            colours.append([model, *map(fixed, scores[j, 4:])])
            regressions.append([model, *(z[j] for z in losses)])
            stages.append([model, *(fixed(v[j]) for v in stages_rgb)])
            ages.append([model, *(fixed(v[j]) for v in ages_paired)])
            centres.append([model, *(fixed(v[j]) for v in stable_centre)])
            for measure in ("pixel", "patch"):
                point = max((g["target"]["all"][measure+"_growth"][j] for g in selected(doc)), key=lambda p:p[0])
                d, ref, val, i, t, x, y = point
                if j:
                    peaks.append([model, "1 × 1" if measure == "pixel" else "5 × 5",
                                  "`"+keys[i]+"`", t, f"{x}, {y}", fixed(ref), fixed(val), fixed(d)])
    return [table(["Yöntem", "RGB", "Değişim", "Duruş", "Açılma", "Yeni alan", "Yeni adım", "Yeni renk"], rows),
            table(["Yöntem", "R−G", "B−G", "Y", "Renk kaybı", "İç aşım", "Dış aşım", "Kenar kaybı"], colours),
            table(["Yöntem", "Pencere", "Koşul", "Kare", "x, y", "V3", "Yöntem hatası", "Artış"], peaks),
            table(["Yöntem", "İlk temas", "Gidiş", "Hareket", "Duruş", "Dönüş", "Tümü"], stages),
            table(["Yöntem", "Açılma", "+1", "+2", "+3", "+4", "+5", "+6"], ages),
            table(["Yöntem", "Yaprak", "Benzer", "Farklı", "Işık", "Gölge"], centres),
            table(["Vektör", "Yüzey", "Gözlem", "Hatalı vektör", "Yeni", "Aynı faz", "Diğer faz"], truth),
            table(["Yöntem", "RGB", "Değişim", "Duruş RGB", "Duruş değişimi", "Merkez", "Açılma"], regressions)]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    docs = [read(name) for name in SAMPLES if (D/"evidence"/(name+".json")).exists()]
    for doc in docs:
        verify(doc, docs[0])
    if len(docs) == 3:
        first, second = docs[1:]
        assert first["names"] == second["names"]
        assert all(second["modules"][k] == v for k, v in first["modules"].items())
        # Plane has no change multiplier. All scored centres remain inside the chart,
        # although some neighbours of the outermost 5x5 windows can leave it.
        plane = first["names"].index("plane")
        for key, case in first["cases"].items():
            if "alias" in case:
                continue
            for scope, groups in case["summary"].items():
                for kind, row in groups.items():
                    other = second["cases"][key]["summary"][scope][kind]
                    for metric in ("mae", "delta", "peak"):
                        if row[metric] is not None:
                            assert row[metric][plane] == other[metric][plane]
    output = tables(docs)
    if "--show" in sys.argv:
        print("\n\n".join(output))
    else:
        text = (D/"SURFACE-CPU.md").read_text()
        assert len(docs) == len(SAMPLES) and all(t in text for t in output)
        print("SURFACE-CPU.md eşleşti.")
