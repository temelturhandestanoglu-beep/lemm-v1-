"""Sabit X merkezinde P, Q ve ters yönlü ikili değişim. Yalnız CPU tanısı."""
from pathlib import Path
import os
import sys
import json
import hashlib
import runpy
sys.dont_write_bytecode=True
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import numpy as np
import test_nullprobe as bank
import bandmodel
import nullmodel

D=Path(__file__).resolve().parent
BOOST=runpy.run_path(str(D.parent/"koruma/quiet/quiet.py"))["boost"]
NAMES=["V3","sector","canal","ellipse","quartz","basalt","lumen","helium","horizon"]
MODES=[(trust,slot)for trust in (0,1)for slot in (0,1)]


def sources():
    names=["nullprobe.py","test_nullprobe.py","nullmodel.py","nullplan.py","evidence/sensitivity.json",
           "bandmodel.py","bandplan.py","bandbasis.py","evidence/bandfit.json","echomodel.py",
           "../koruma/quiet/quiet.py","bandsteps.py","calibration.py"]
    return {f:hashlib.sha256((D/f).read_bytes()).hexdigest()for f in names}


def v3(patches):
    x,p,q=(v.reshape(-1,3,3)for v in patches.transpose(1,0,2,3,4))
    return (q+BOOST(x,p,q))[1::3,1]


def evaluate(centres,past,trust,slot,cancellation):
    x,p,q=centres
    opts=dict(slot=slot,age=0.,past=past[slot],gap=1.-trust,usable=bool(trust),
              change=0. if trust else -1.)
    out={**bandmodel.pic(x,p,q,**opts),**nullmodel.pic(x,p,q,**opts)}
    assert list(out)==NAMES[1:]
    z=np.stack(list(out.values()),axis=1)
    assert z.dtype==np.float64 and np.isfinite(z).all() and z.min()>=0. and z.max()<=1.
    if not trust:
        # z + 1*(light-z) is not bitwise identical for distinct z.
        difference=float(abs(z-z[:,:1]).max())*255.
        assert difference<1.e-11
        rounded=quant(z)
        cancellation["peak"]=max(cancellation["peak"],difference)
        cancellation["rgb8_vs_sector"]+=int(np.count_nonzero(rounded!=rounded[:,:1]))
    return z


def quant(x):
    return np.rint(x.astype(np.float16).astype(float)*255.).astype(np.int16)


def opp(x):
    return x[...,[0,2]]-x[...,1:2]


def delta(a,b):
    return abs(opp(b)-opp(a)).max(-1)


def measure(first,second,base,trial):
    a,b=quant(first),quant(second)
    stable=delta(a,b)==0
    fixed=(a==b).all(-1)
    assert np.all(~fixed|stable)
    raw=delta(base*255.,trial*255.)
    rounded=delta(quant(base),quant(trial))
    return stable,fixed,raw,rounded


def tally(parts,dark):
    stable,fixed,raw,rounded=[np.concatenate(v)for v in zip(*parts)]
    r={}
    for name,select in (("all",np.ones_like(stable)),("dark",dark),("rest",~dark)):
        ok=stable&select
        idx=np.flatnonzero(ok)
        a,b=raw[ok],rounded[ok]
        step=b>1
        assert len(idx)
        loc=idx[b.argmax(0)]
        result=dict(n=int(select.sum()),stable=int(ok.sum()),rgb_stable=int((fixed&select).sum()),
            new=step.sum(0).tolist(),new_rgb_stable=(step&fixed[ok,None]).sum(0).tolist(),
            raw_over=(a>1.+1.e-10).sum(0).tolist(),
            rounding_required=(step&(a<=1.+1.e-10)).sum(0).tolist(),
            raw_peak=a.max(0).tolist(),rounded_peak=b.max(0).tolist(),
            worst=[[int(j%bank.N),int(j//bank.N//2),int(2*((j//bank.N)%2)-1)]for j in loc])
        r[name]=result
    for k in ("n","stable","rgb_stable","new","new_rgb_stable","raw_over","rounding_required"):
        np.testing.assert_array_equal(r["all"][k],np.add(r["dark"][k],r["rest"][k]))
    return r


def run():
    inputs=sources()
    assert inputs["test_nullprobe.py"]=="dcc85bd31d6375191ccbcdafdca047adba1b3d7fb8bf1f620038033f9411071e"
    patches=bank.samples()
    assert bank.digest(patches)==bank.PIN
    patches=patches.astype(float)/1020.
    x,p,q=old=patches[:,:,1,1].transpose(1,0,2)
    past=(p-x,q-p)
    first=v3(patches)
    cancellation=dict(peak=0.,rgb8_vs_sector=0)
    baseline={key:evaluate(old,past,*key,cancellation)for key in MODES}
    np.testing.assert_array_equal(baseline[1,0],baseline[1,1])
    dark=np.tile((x@[.25,.5,.25])<=.105,6)
    assert dark.sum()==bank.N*3
    tables={}
    for tag,moves in zip(bank.CASES,bank.MOVES,strict=True):
        chunks={key:[] for key in MODES}
        for move in moves:
            new=patches.copy()
            new[:,1:,1,1]=(patches[:,1:,1,1]*1020.+move)/1020.
            assert new.min()>=0. and new.max()<=1.
            now=new[:,:,1,1].transpose(1,0,2)
            second=v3(new)
            for key in MODES:
                trial=evaluate(now,past,*key,cancellation)
                if key==(1,0):
                    control=trial
                if key==(1,1):
                    np.testing.assert_array_equal(control,trial)
                if tag=="P" and key[0]:
                    np.testing.assert_array_equal(trial[:,4],baseline[key][:,4])
                chunks[key].append(measure(first,second,baseline[key],trial))
        table=tables[tag]={f"trust{t}_slot{s}":tally(chunks[t,s],dark)for t,s in MODES}
        assert table["trust1_slot0"]==table["trust1_slot1"]
        for mode,r in table.items():
            d=r["all"]
            print(tag,mode,d["stable"],d["new"],d["rounded_peak"],flush=True)
    assert sources()==inputs
    return dict(inputs=inputs,bank_sha256=bank.PIN,seed=bank.SEED,centres=bank.N,
                names=NAMES[1:],reference=NAMES[0],strength=3.,cancellation=cancellation,numpy=np.__version__,results=tables)


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    report=run()
    (D/"evidence/nullprobe.json").write_text(json.dumps(report,indent=1,allow_nan=False,default=np.generic.item)+"\n")
