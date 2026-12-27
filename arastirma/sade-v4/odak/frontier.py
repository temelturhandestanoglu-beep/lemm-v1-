"""Üç RMS kısıtı için yalnız ölçümde kullanılan serbest uzay alt sınırı."""
import argparse
import itertools
import json
import math
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[key] = "1"
import stills
import material
import numpy as np

HERE = Path(__file__).resolve().parent
FILE = HERE / "evidence/frontier.json"
CENTRES = ("N1", "X", "Q")
SIGNS = np.array([1., -1., -1.])
EPS = 1.e-9
MODES = {"N1": (0,), "N1_X": (0, 1), "N1_Q": (0, 2), "all": (0, 1, 2)}


def sources():
    files = material.sources([])
    files["odak/frontier.py"] = material.digest(Path(__file__))
    return files


def solve(g, radii2, required):
    """Küre kesişimlerini tara. Uygun nokta ve ikil alt sınır eşleşmeden sonuç döndürme."""
    assert np.linalg.eigvalsh(g).min() > 0.
    c = np.diag(g)-radii2
    for size in range(len(required)+1):
        for sub in itertools.combinations(required, size):
            ids = list(sub)
            if size:
                small = g[np.ix_(ids, ids)]
                # Etkin kürelerde 2 G a = t 1 + c. a(t) = p t + q.
                p, q = .5*np.linalg.solve(small, np.stack((np.ones(size), c[ids]), 1)).T
                roots = np.roots([p@small@p, 2*p@small@q-1., q@small@q])
            else:
                roots = [0.]
            for t in roots:
                if not np.isreal(t) or t.real < 0.:
                    continue
                a = np.zeros(3)
                if size:
                    a[ids] = p*t.real + q
                if 1.-a.sum() <= 0.:
                    continue
                lam = a*SIGNS/(1.-a.sum())
                if lam.min() < -EPS:
                    continue
                lam = np.maximum(0., lam)
                objective = a@g@a
                dist2 = objective - 2.*g@a + np.diag(g)
                slack = SIGNS*(radii2-dist2)
                if min(slack[list(required)]) < -EPS:
                    continue
                # Her λ ≥ 0 için bağımsız alt sınır. Eşitlik küresel eniyiliği kanıtlar.
                z = lam*SIGNS
                k = 1.+z.sum()
                assert k > 0. and np.max(abs(a-z/k)) < EPS
                lower = z@c - (z@g@z)/k
                assert abs(objective-lower) < EPS and abs(lam@slack) < EPS
                assert abs(objective-t.real) < EPS
                return dict(rms=math.sqrt(objective), lower_squared=float(lower),
                            gap_squared=float(objective-lower), multipliers=lam.tolist(),
                            active=[CENTRES[i] for i in ids],
                            distances=dict(zip(CENTRES, np.sqrt(dist2).tolist())))
    raise ValueError("Alt sınır ile eşleşen uygun nokta bulunamadı")


def self_test():
    # Bağımsız 3 boyutlu örneklerde etkin kümelerin sekizini de kur.
    for mask in range(8):
        lam = np.array([.7, .2, .1])*[(mask >> i) & 1 for i in range(3)]
        z = lam*SIGNS
        u = z/(1.+z.sum())
        radii2 = np.sum((np.eye(3)-u)**2, axis=1) + .01*SIGNS*(lam == 0.)
        case = solve(np.eye(3), radii2, MODES["all"])
        np.testing.assert_allclose(case["multipliers"], lam, rtol=0., atol=EPS)
        assert abs(case["rms"]-np.linalg.norm(u)) < EPS


def collect(folder):
    functions, _ = material.modules([])
    archives = {k: json.loads((HERE / "evidence" / (k+".json")).read_text())
                for k in set(material.CONTROL.values())}
    items = []
    i, j = np.indices((8, 16))
    for style in stills.STYLES:
        x,p,q,one,three = stills.st.read(folder, style)
        v3 = q+stills.st.boost(x,p,q)
        support = np.broadcast_to(stills.axis.support(x), x.shape)
        n,m = stills.around(p-x), stills.around(x)
        for phase in (0, 1, 2, 3):
            a,b,c,n1,n3,ref,ap,ax,tap = [
                stills.sub(z, phase) for z in (x,p,q,one,three,v3,n,m,support)]
            assert a.shape == (32,108,108,3)
            ids = (16*i+j)[(j+2*i)%4 == phase].tolist()
            axes = dict(N1=n1, X=a, Q=c, N3=n3)
            vectors = np.stack([((axes[k]-n3)*255.).ravel() for k in CENTRES])
            gram = vectors@vectors.T/n3.size
            # Yalnız mevcut adayların yeniden ölçümü. Hedefler ve V3 çağrıya girmez.
            shield = stills.axis.pic(a,b,c,ap,ax,second=tap[..., :1])["shield"]
            controls = dict(X=a, P=b, Q=c, N1=n1, N3=n3, V3=ref, shield=shield)
            for value in (a,b,c):
                value.flags.writeable = False
            for name, fn in functions.items():
                controls[name] = fn(a,b,c)[name]
            rows = {}
            for key, y in controls.items():
                assert np.isfinite(y).all() and y.min() >= -EPS and y.max() <= 1.+EPS
                r = rows[key] = {k: stills.rms(255.*(y-v)) for k,v in axes.items()}
                if key in material.CONTROL or key == "Q":
                    label = "second" if key == "Q" else key
                    src = "stills" if key == "Q" else material.CONTROL[key]
                    prior = archives[src]["groups"][style][str(phase)]
                    assert prior["ids"] == ids
                    for target in ("N1", "N3"):
                        assert abs(r[target]-prior["rows"][label][target]) < EPS
            items.append(dict(style=style, phase=phase, ids=ids, gram=gram.tolist(), rms=rows))
            print(style, phase, "ölçümler eşleşti", flush=True)
    return items


def pool(items):
    assert items and all(len(row["ids"]) == 32 for row in items)
    g = np.mean([r["gram"] for r in items], axis=0)
    table = {key: {axis: math.sqrt(sum(r["rms"][key][axis]**2 for r in items)/len(items))
                   for axis in (*CENTRES, "N3")} for key in items[0]["rms"]}
    for i,name in enumerate(CENTRES):
        assert abs(table[name]["N3"]**2-g[i,i]) < EPS
        for j,other in enumerate(CENTRES):
            assert abs(table[name][other]**2-(g[i,i]+g[j,j]-2*g[i,j])) < EPS
    radii = np.array([table["V3"][k] for k in CENTRES])
    bounds = {mode: solve(g, radii**2, active) for mode,active in MODES.items()}
    triangle = max(0., table["N1"]["N3"]-radii[0])
    assert abs(triangle-bounds["N1"]["rms"]) < EPS
    joint = bounds["all"]
    assert all(b["rms"] <= joint["rms"]+EPS for b in bounds.values())
    for row in table.values():
        violation = SIGNS*(np.array([row[k] for k in CENTRES])-radii)
        row["violations"] = [k for k,v in zip(CENTRES,violation) if v > EPS]
        for mode, active in MODES.items():
            cert = bounds[mode]
            # İkil eşitsizlik hem uygun hem uygunsuz kayıtlar için geçerlidir.
            diff2 = np.array([row[k]**2 for k in CENTRES])-radii**2
            lagrange = row["N3"]**2 + np.dot(cert["multipliers"], SIGNS*diff2)
            assert lagrange >= cert["lower_squared"]-EPS
            if max(violation[list(active)]) <= EPS:
                assert row["N3"] >= cert["rms"]-EPS
    assert not table["V3"]["violations"]
    return dict(tiles=32*len(items), channels=32*108*108*3*len(items), gram=g.tolist(),
                rms=table, bounds=bounds, triangle=float(triangle))


def summarize(items):
    out = {}
    for split, fit in (("fit", True), ("test", False)):
        part = [r for r in items if (r["phase"] == 0) == fit]
        row = out[split] = pool(part)
        assert row["tiles"] == (96 if fit else 288)
        row["styles"] = {}
        for style in stills.STYLES:
            subset = [r for r in part if r["style"] == style]
            ids = [x for r in subset for x in r["ids"]]
            assert sorted(ids) == [i for i in range(128) if ((i%16+2*(i//16))%4 == 0) == fit]
            row["styles"][style] = pool(subset)
        for name,src in material.CONTROL.items():
            prior = json.loads((HERE/"evidence"/(src+".json")).read_text())[split][name]
            assert all(abs(row["rms"][name][k]-prior[k]) < EPS for k in ("N1","N3"))
        row["separate_styles_rms"] = math.sqrt(sum(
            s["bounds"]["all"]["rms"]**2 for s in row["styles"].values())/3.)
        assert row["separate_styles_rms"] >= row["bounds"]["all"]["rms"]-EPS
    return out


def verify_unrestricted(folder, summary):
    # Sadece geometrik tanığın doğrulanması. Piksel dizileri dışarı verilmez.
    checks = {k: dict(channels=0, below=0, above=0, sums=np.zeros(4)) for k in summary}
    for style in stills.STYLES:
        x,_,q,one,three = stills.st.read(folder, style)
        for phase in range(4):
            mode = "test" if phase else "fit"
            audit = checks[mode]
            a,b,c,t = [255.*stills.sub(v, phase) for v in (one,x,q,three)]
            z = SIGNS*np.array(summary[mode]["bounds"]["all"]["multipliers"])
            witness = (t + z[0]*a + z[1]*b + z[2]*c)/(1.+z.sum())
            audit["channels"] += t.size
            audit["below"] += int((witness < -EPS).sum())
            audit["above"] += int((witness > 255.+EPS).sum())
            audit["sums"] += [np.sum((witness-v)**2) for v in (a,b,c,t)]
    for mode, audit in checks.items():
        cert = summary[mode]["bounds"]["all"]
        assert audit["channels"] == summary[mode]["channels"]
        values = np.sqrt(audit.pop("sums")/audit["channels"])
        np.testing.assert_allclose(values, [*(cert["distances"][k] for k in CENTRES), cert["rms"]],
                                   atol=EPS, rtol=0.)
        audit["rms"] = dict(zip((*CENTRES,"N3"), values.tolist()))
    return checks


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Denetimler için Python -O kullanmayın")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path, nargs="?")
    parser.add_argument("--check", action="store_true", help="JPEG okumadan sayısal kaydı denetle")
    args = parser.parse_args()
    self_test()
    sha = sources()
    if args.check:
        archive = json.loads(FILE.read_text())
        assert sha == archive["sha256"]
        splits = summarize(archive["groups"])
        assert splits == archive["splits"]
        for mode, audit in archive["unrestricted"].items():
            row = splits[mode]
            cert = row["bounds"]["all"]
            assert audit["channels"] == row["channels"]
            assert abs(audit["rms"]["N3"]-cert["rms"]) < EPS
            assert all(abs(audit["rms"][k]-cert["distances"][k]) < EPS for k in CENTRES)
    else:
        if args.data is None:
            parser.error("JPEG dizini veya --check gerekli")
        groups = collect(args.data)
        splits = summarize(groups)
        validation = verify_unrestricted(args.data, splits)
        assert sources() == sha
        archive = dict(sha256=sha, order=CENTRES, numpy=np.__version__,
                       groups=groups, splits=splits, unrestricted=validation)
        FILE.write_text(json.dumps(archive, indent=1, allow_nan=False)+"\n")
    for key, row in splits.items():
        print(key, row["tiles"], "V3", row["rms"]["V3"]["N3"], "sınır", row["bounds"]["all"])
