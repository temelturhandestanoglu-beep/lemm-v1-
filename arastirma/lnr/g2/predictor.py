"""Descriptive grouping only, never a scoring mask for acceptance."""
from pathlib import Path
import numpy as np
import json
from game_target import pairs, LEVELS, _luma


def summarize(x,t):
    pad=np.pad(x,((0,0),(1,1),(1,1),(0,0)),mode='edge')
    center=_luma(x)
    p=_luma(pad)
    neighbors=np.stack([p[:,1:-1,:-2],p[:,1:-1,2:],p[:,:-2,1:-1],p[:,2:,1:-1]])
    edge=np.ptp(np.lib.stride_tricks.sliding_window_view(p,(3,3),axis=(1,2)),axis=(-2,-1))
    mean4=neighbors.mean(0)
    correction=_luma(t)-center
    anchor=mean4-center
    response=np.max(np.abs(t-x),axis=-1)>.01
    opposite=((neighbors-center)> .08).sum(0)
    reverse=((neighbors-center)<-.08).sum(0)
    n=np.maximum(opposite,reverse)
    d={}
    for name,mask in (("edge",edge>=.10),("strong",edge>=.5),("flat",edge<.10),
                      ("single",n==1),("corner",n==2),("thin",n>=3)):
        count=int(mask.sum())
        a,b=anchor[mask],correction[mask]
        ma=np.abs(a)
        d[name]=dict(n=count,coverage=count/mask.size,
            response=float(response[mask].mean()) if count else None,
            recall=float(response[mask].sum()/response.sum()),
            slope=float((a*b).sum()/(a*a).sum()) if (a*a).sum() else None,
            # Argmin of sum |(T-X)-beta*(mean4-X)| via weighted median.
            l1=None)
        good=ma>1e-6
        if good.any():
            vals=b[good]/a[good]
            order=np.argsort(vals)
            cdf=np.cumsum(ma[good][order],dtype='d')
            d[name]["l1"]=float(vals[order[np.searchsorted(cdf,.5*cdf[-1])]])
    return d


def study(root):
    """Dev-only leave-one-level-out estimate. No game images leave the local directory."""
    arrays={level:pairs(Path(root)/f"L{i}") for i,level in enumerate(LEVELS)}
    data={name:summarize(*sample) for name,sample in arrays.items()}
    estimates={}
    for held,(x,t) in arrays.items():
        # Robustly combine per-level slopes without looking at the held-out correction.
        coefficients=[0.]+[float(np.median([r[key]["l1"] for name,r in data.items()
                       if name!=held and r[key]["l1"] is not None])) for key in ("single","corner","thin")]
        p=np.pad(x,((0,0),(1,1),(1,1),(0,0)),mode="edge")
        rgb=np.stack([p[:,1:-1,:-2],p[:,1:-1,2:],p[:,:-2,1:-1],p[:,2:,1:-1]])
        d=_luma(rgb)-_luma(x)
        n=np.maximum((d>.08).sum(0),(d<-.08).sum(0))
        z=np.array(coefficients,dtype="f")[n.clip(0,3)]
        y=(x+z[...,None]*(rgb.mean(0)-x)).clip(0,1)
        raw=float(abs(x-t).mean(dtype=np.float64))
        test=float(abs(y-t).mean(dtype=np.float64))
        estimates[held]=dict(coefficients=coefficients,raw=raw,test=test,delta=raw-test)
    return dict(id="target05-LOO", groups=data, held_out=estimates)


if __name__=="__main__":
    import sys
    print(json.dumps(study(Path(sys.argv[1])),allow_nan=False,indent=2))
