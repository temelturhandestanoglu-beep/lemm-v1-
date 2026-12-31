"""Validate the 16 frame records. Summaries use families as the sampling unit."""
from pathlib import Path
import gzip,sys
import numpy as np
from identity import read,sha,encode
if __package__:
    from . import native42 as m
else:
    import native42 as m


def verify(row,i,w):
    ref=m.REF/f"native-{i}-{w}.json"
    spec=read(ref)
    expected=spec["result"]
    if (row["index"]!=i or row["width"]!=w or row["height"]!=w*9//16 or
        row["family"]!=spec["spec"]["family"] or row["reference"]!=sha(ref) or
        row["sha"]!=expected["sha"] or row["counts"]!=expected["counts"]):
        raise ValueError("inconsistent frame identity")
    if any(not np.allclose(v,expected[k],atol=1e-12,rtol=0) for k,v in row["X"].items()):
        raise ValueError("wrong raw scores")
    sample=row["sample"]
    if set(sample["paired"])!={"X","s32","g32"} or sample["n_per_class"]!=m.N or set(sample["scores"])!={"X","R42","s32","g32"}:
        raise ValueError("sample size or controls")
    for values,paired,counts in ((row,{"X":row["paired"]},row["counts"]),
                             (sample["scores"],sample["paired"],np.ones(7))):
        for k in (*paired,"R42"):
            v=values[k]
            if (abs(np.average(v["material"],weights=counts)-v["all"])>1e-12 or
                abs(np.mean(v["material"][1:])-v["balanced"])>1e-12):
                raise ValueError("incorrect aggregate")
            if k!="R42" and m.delta(values["R42"],v)!=paired[k]:
                raise ValueError("unpaired difference")


def metrics(values,draws):
    a=np.array(values,dtype="d")
    if not np.isfinite(a).all() or len(a)!=8:
        raise ValueError("eight finite families required")
    ci=np.quantile(a[draws].mean(1),[.025,.975],axis=0)
    return dict(mean=a.mean(0).tolist(),lower=ci[0].tolist(),upper=ci[1].tolist(),
                improved=(a<0).sum(0).tolist(),worst=a.max(0).tolist())


def summarize(rows,sampled):
    draws=np.random.default_rng(2027).integers(8,size=(4000,8))
    raw=[row["sample"]["scores"] if sampled else row for row in rows]
    names=("X","R42","s32","g32") if sampled else ("X","R42")
    mean={k:{key:np.mean([v[k][key] for v in raw],axis=0).tolist()
             for key in ("all","balanced","material")} for k in names}
    diff={k:{key:metrics([np.subtract(v["R42"][key],v[k][key]) for v in raw],draws)
             for key in mean[k]} for k in names if k!="R42"}
    return dict(scores=mean,difference=diff)


def build(folder):
    inputs=[read(folder/f"frame-{i}-{w}.json") for i in range(8) for w in m.W]
    cfg=inputs[0]["setup"]
    if cfg["model"]!=m.PIN or cfg["script"]!=sha(m.__file__) or any(v["setup"]!=cfg for v in inputs):
        raise ValueError("wrong measurement implementation")
    rows=[item["result"] for item in inputs]
    summaries={}
    for w in m.W:
        frames=[row for row in rows if row["width"]==w]
        for i,row in enumerate(frames):verify(row,i,w)
        if len(frames)!=8:raise ValueError("coverage")
        summaries[str(w)]=dict(full=summarize(frames,False),sample=summarize(frames,True))
    if len(set(row["sha"]["x"] for row in rows))!=16:raise ValueError("duplicate frame")
    return dict(setup=cfg,report=sha(__file__),frames=rows,summary=summaries,
                bootstrap=dict(seed=2027,draws=4000,unit="family"),acceptance=False)


if __name__=="__main__":
    result=build(Path(sys.argv[1]))
    with Path(sys.argv[2]).open("xb") as out:out.write(gzip.compress(encode(result),mtime=0))
    for w,g in result["summary"].items():
        vals=g["full"]["scores"]
        print(w,"full",vals["X"],vals["R42"])
        print(w,"differences",g["full"]["difference"]["X"])
        print(w,"sample",[(k,v["balanced"]) for k,v in g["sample"]["scores"].items()])
