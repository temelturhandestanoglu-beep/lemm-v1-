"""Series 19 diagnostic. Match normal line events before and after byte-cell storage."""
from contextlib import contextmanager
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

THREADS = ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS")
if __name__ == "__main__":
    sys.dont_write_bytecode = True
    for k in THREADS:
        os.environ[k] = "1"
import numpy as np

D = Path(__file__).resolve().parent
ROOT = D.parent
OUT = D/"evidence/celllines.json"
REF = D/"evidence/lines_lock.json"
ORIGINAL = ("V3","shield","flint","slate","jasper","chert")
PAIR = ("flint","jasper")
NAMES = [*ORIGINAL,"flint_cell","jasper_cell"]
REFS = ("hue","empty")
CODES = ("raw","fp16_rgb8")
EPS = 1.e-10


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


@contextmanager
def libraries():
    # The original CPU scripts temporarily change the import path and aliases.
    aliases = ("filament","oblique","axis","candidates","rgbprojection","celllines_quiet")
    old = {k:sys.modules.pop(k,None) for k in aliases}
    path,write = sys.path[:],sys.dont_write_bytecode
    env = {k:os.environ.get(k) for k in THREADS}
    try:
        sys.dont_write_bytecode = True
        sys.path.insert(0,str(D))
        def get(file):
            return SimpleNamespace(**runpy.run_path(str(D/file)))
        yield get("lines.py"),get("cell.py"),get("lockmodel.py")
    finally:
        sys.path[:] = path
        sys.dont_write_bytecode = write
        for k,v in old.items():
            sys.modules.pop(k,None)
            if v is not None:
                sys.modules[k] = v
        for k,v in env.items():
            if v is None:
                os.environ.pop(k,None)
            else:
                os.environ[k] = v


def sources(lines):
    files = ("celllines.py","cell.py","lockmodel.py","lockplan.py","lockops.py","supportmodel.py",
             "supportplan.py","nullplan.py","bandbasis.py","echomodel.py","rgbprojection.py",
             "evidence/lockfit.json","evidence/supportfit.json","evidence/sensitivity.json",
             "evidence/gradweights.json","evidence/weights.json","evidence/lines_lock.json")
    before = json.loads(REF.read_text())
    assert sha(REF)=="1acfcce122be70907fb2c298c414d5b4fc696ddfa5236c868e9a19434df58305"
    assert before["sha256"]==lines.provenance(D/"lockmodel.py")
    assert before["names"]==list(ORIGINAL)
    return {**before["sha256"],**{"odak/"+k:sha(D/k) for k in files}}


def batch(t,lines,cell,lock):
    q = np.clip(t[2],0.,1.)
    out = {"shield":lines.axis.batch(t)["shield"],**lock.batch(t)}
    assert tuple(out)==ORIGINAL[1:] and q.dtype==np.float64
    for name in PAIR:
        y = out[name]
        z,byte = cell.store(q,y)
        assert z.dtype==np.float64
        # An external observer reads the FP64 output through the original pipeline.
        np.testing.assert_array_equal(lines.filament.rounded(z*255.),byte)
        out[name+"_cell"] = z
    return out


def coordinates(suite,key,f,h,oblique,q):
    _,region,side,dy,op,phase,*pair = key.split("/")
    i, = np.flatnonzero((f.EDGE==(region=="edge"))&(f.SIDE==int(side))&(f.DY==int(dy)))
    if suite=="filament":
        return i,np.full_like(f.Y,f.X[i]),f.Y,f.AT[i]
    if suite=="transverse":
        j = list(h.PAIRS).index(pair[0])
        return i,h.COL[j],np.full_like(h.OFF,h.ROW[i]),h.AT[i]
    _,_,y,x,at,_ = oblique.layout(q,f)
    return i,x[i],y[i],at[i]


def signals(data,i,f):
    # Return signed opponent steps in [transition, point, method, channel] order.
    def delta(z):
        return np.diff(z[...,[0,2]]-z[...,1:2],axis=0).transpose(0,2,1,3)
    result = {}
    for code,convert in (("raw",lambda z:z),("fp16_rgb8",f.rounded)):
        clean,a,b = [convert(t[:,:,i]) for t in data[:3]]
        result[code] = dict(hue=delta(a-b),empty=delta(np.concatenate((a-clean,b-clean),axis=2)))
    return result


def pair_stats(before,after,stable):
    old = stable & (before>1.+EPS)
    now = stable & (after>1.+EPS)
    both = old & now
    return dict(n=int(stable.size),stable=int(stable.sum()),before=int(old.sum()),after=int(now.sum()),
                removed=int((old&~now).sum()),introduced=int((now&~old).sum()),kept=int(both.sum()),
                decreased=int((both&(after<before-EPS)).sum()),increased=int((both&(after>before+EPS)).sum()),
                same=int((both&(abs(after-before)<=EPS)).sum()))


def describe(rows):
    result = {}
    for ref in REFS:
        result[ref] = {}
        for name in PAIR:
            first,last = NAMES.index(name),NAMES.index(name+"_cell")
            events,stats,extreme = [],{},{}
            def witness(k,value,rec):
                if k not in extreme or extreme[k]["value"]<value:
                    extreme[k] = dict(value=float(value),sample=rec)
            better = worse = 0
            for key,(measures,steps,xy) in rows.items():
                x,y,at = xy
                raw,rounded = [steps[c][ref] for c in CODES]
                peaks = [abs(z).max(-1) for z in (raw,rounded)]
                for code,z in zip(CODES,peaks,strict=True):
                    counts = pair_stats(z[...,first],z[...,last],z[...,0]<EPS)
                    for metric,v in counts.items():
                        total = stats.setdefault(code,{})
                        total[metric] = total.get(metric,0)+v
                v = peaks[1]
                pre,post = v[...,first],v[...,last]
                stable = v[...,0]<EPS
                rms = measures["fp16_rgb8"][ref][0]["step"]
                better += int(rms[last]<rms[first]-EPS)
                worse += int(rms[last]>rms[first]+EPS)
                def sample(t,j):
                    p = j%len(x)
                    t0 = int(at[p])+int(t)-4
                    ids = [0,1,first,last]
                    return dict(case=key,kind="hue" if ref=="hue" else ("hot" if j<len(x) else "cold"),
                                x=int(x[p]),y=int(y[p]),frame=t0+1,age=int(t)-3,
                                display=rounded[t,j,ids].astype(int).tolist(),raw=raw[t,j,ids].tolist())
                for lab,z in (("before_peak",pre),("after_peak",post),("growth",post-pre)):
                    t,j = np.unravel_index(z.argmax(),z.shape)
                    witness(lab,z[t,j],sample(t,j))
                for t,j in np.argwhere(stable&((pre>1.+EPS)|(post>1.+EPS))):
                    rec = sample(t,j)
                    a,b = pre[t,j],post[t,j]
                    tag = "introduced" if a<=1.+EPS else "removed" if b<=1.+EPS else "kept"
                    events.append(dict(status=tag,**rec))
                    witness(tag,b if tag!="removed" else a,rec)
                    if b>1.+EPS:
                        witness("stable_peak",b,rec)
            result[ref][name] = dict(stats=stats,step_cases=dict(better=better,worse=worse,same=len(rows)-better-worse),
                                      extremes=extreme,events=events)
    return result


def check_original(data):
    old = json.loads(REF.read_text())
    def compare(value,expected):
        if isinstance(expected,dict):
            assert value.keys()==expected.keys()
            for k in expected:
                compare(value[k],expected[k])
        elif isinstance(expected,list):
            assert value[:len(ORIGINAL)]==expected,(value,expected)
        else:
            assert value==expected
    assert data["names"]==NAMES and data["groups"]["normal"]["n"]==192
    compare(data["groups"]["normal"],old["groups"]["normal"])
    expected = {k:v for k,v in old["regions"].items() if "/normal/" in k}
    compare(data["regions"],expected)
    for ref,n in zip(REFS,(18432,36864),strict=True):
        for name in PAIR:
            item = data["pairs"][ref][name]
            for code in CODES:
                r = data["groups"]["normal"][code][ref]
                a = item["stats"][code]
                assert a["n"]==r["n"]==n and a["stable"]==r["stable"]
                assert a["before"]==r["new_over1"][NAMES.index(name)]==a["kept"]+a["removed"]
                assert a["after"]==r["new_over1"][NAMES.index(name+"_cell")]==a["kept"]+a["introduced"]
                assert a["kept"]==a["same"]+a["decreased"]+a["increased"]


def run():
    with libraries() as (lines,cell,lock):
        pins = sources(lines)
        f = lines.filament.load(ROOT/"omuz/filament.py")
        h = lines.filament.load(ROOT/"omuz/transverse.py")
        h.f = f
        d = f.load(ROOT/"bagimsiz/directional.py")
        d.q = d.load(ROOT/"koruma/quiet/quiet.py","celllines_quiet")
        d.batch = lambda t:batch(t,lines,cell,lock)
        f.check()
        assert np.array_equal(f.AGES,np.arange(-4,9))
        f.measures = lines.measured
        original_cases = f.cases
        pooled,regions = {},{}
        for suite in lines.SUITES:
            reference = lines.reference(suite)
            def capture(data,op,phase):
                original = original_cases(data,op,phase)
                return {key:(rec,data) for key,rec in original.items() if key.startswith("normal/")}
            f.cases = capture
            rows = {}
            for op in d.q.MODELS:
                for phase in (0,1):
                    if suite=="filament":
                        cases = capture(f.run(d,op,phase),op,phase)
                    elif suite=="transverse":
                        cases = h.run(d,op,phase)
                    else:
                        cases = lines.oblique.run(d,f,op,phase)
                    assert d.NAMES==NAMES
                    for key,(rec,data) in cases.items():
                        i,x,y,at = coordinates(suite,key,f,h,lines.oblique,d.q)
                        signed = signals(data,i,f)
                        for code in CODES:
                            for ref in REFS:
                                target = reference["cases"][key][code][ref]
                                lines.verify(rec[code][ref][0],reference,target,key)
                                peak = abs(signed[code][ref]).max(-1).reshape(-1,len(NAMES))
                                np.testing.assert_array_equal(rec[code][ref][1],peak)
                        rows[key] = (rec,signed,(x,y,at))
            assert set(rows)=={k for k in reference["cases"] if k.startswith("normal/")}
            for region in ("inside","edge"):
                label = "normal/"+region
                part = {suite+"/"+k:v for k,v in rows.items() if k.startswith(label+"/")}
                regions[suite+"/"+label] = lines.summary([r[0] for r in part.values()])
                pooled.update(part)
            print(suite,len(rows),flush=True)
        normal = lines.summary([r[0] for r in pooled.values()])
        assert sources(lines)==pins
        doc = dict(names=NAMES,inputs=pins,numpy=np.__version__,groups=dict(normal=normal),regions=regions,
                   cases=list(pooled),pairs=describe(pooled))
        check_original(doc)
        return doc


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args = parser.parse_args()
    doc = run()
    if args.check:
        assert doc==json.loads(OUT.read_text())
        print("celllines.json matched")
    else:
        OUT.write_text(json.dumps(doc,separators=(",",":"),allow_nan=False)+"\n")
        print(OUT)
