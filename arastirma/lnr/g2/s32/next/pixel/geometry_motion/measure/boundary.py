"""Dev-only probes for confidence lost at changing shape/depth and subpixel boundaries."""
import argparse
from pathlib import Path
import numpy as np
from benefit import base
from identity import sha
import visibility,gmbank
from . import learn_visibility as learner
from . import disocclusion as openings


def predictions(x,spec):
    params=np.asarray(spec["weights"],"<f4")
    if len(params)!=18 or gmbank.digest(params.tobytes())!=spec["sha"]:
        raise ValueError("linear control weights")
    logit=x@params[:-1]+params[-1]
    # Strong previous front motion evidence can remain present even if the
    # nearest prior projected sample moves in depth by more than 0.75%.
    front=x[:,3]
    camera=x[:,8]<.125
    old=x[:,15]
    projected=x[:,12]
    supported=np.minimum(front,np.maximum(old,projected))
    passed=logit>0.
    yield "linear",passed
    for vote in (.35,.50,.65):
        strong=camera&(supported>vote)
        yield f"front-{vote:g}",strong|passed
        yield f"replace-{vote:g}",np.where(camera&(old>.01),strong,passed)
    for margin in (.5,1.,2.,3.):
        yield f"odds-{margin:g}",(logit+margin*camera*supported)>0.


def run(path):
    ref=base.load(path)
    if not ref["dev_only"] or ref["source"]["learn_visibility.py"]!=sha(learner.__file__):
        raise ValueError("unknown estimator")
    rows={}
    for domain,name,geo,eligible,hidden,mixed in learner.data("dev"):
        x,where,observed=learner.features(geo)
        moving=np.linalg.norm(geo[1],axis=-1)>.05
        groups=dict(all=eligible,mixed=mixed,interior=eligible&~mixed,
                    motion=eligible&moving,static=eligible&~moving)
        out={}
        for key,estimate in predictions(x,ref["models"]["linear"]):
            positive=np.zeros_like(eligible)
            positive[where]=estimate
            counts={k:visibility.confusion(v,hidden,positive,observed) for k,v in groups.items()}
            if key=="linear" and counts!=ref["rows"][domain][name][key]["groups"]:
                raise ValueError("linear replay changed")
            out[key]=dict(groups=counts,frames=int(eligible.any((1,2)).sum()))
        rows.setdefault(domain,{})[name]=out
    summary=openings.summarize(rows)
    for name in summary["ray"]:
        print(name,[(d,*(round(summary[d][name]["balanced"][metric]["mean"],5)
                      for metric in ("precision","recall"))) for d in summary],flush=True)
    return dict(dev_only=True,source=sha(__file__),reference=sha(path),rows=rows,summary=summary)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("reference",type=Path)
    p.add_argument("out",type=Path)
    args=p.parse_args()
    base.save(args.out,run(args.reference))
