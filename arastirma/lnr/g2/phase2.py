"""Paired translations, signed halo profiles and slow-flow controls. No state across inputs."""
import hashlib
import importlib.util
from pathlib import Path
import sys

import numpy as np

A1_ID = "ffce5e0da7689ad92ac1eb67cee2903ff3f2fdb801d7ac1104848b66a87226bb"
A1_ROOT = next(p for p in Path(__file__).resolve().parents if (p/"model/A1.lnm").is_file())
COLORS = {"gray": ([.1]*3,[.8]*3), "dark": ([.003]*3,[.105]*3),
          "color": ([.78,.02,.02],[.015,.86,.98])}
ROW = ["bright","dark","bright_width","dark_width","bright_energy","dark_energy",
       "low_bright","low_dark","high_bright","high_dark"]
THRESHOLD = .001


def _legacy():
    spec = importlib.util.spec_from_file_location("a1_metrics_readonly", A1_ROOT/"tools/metrics.py")
    module = importlib.util.module_from_spec(spec)
    prev = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = prev
    return module


def _layers(x):
    data = (A1_ROOT/"model/A1.lnm").read_bytes()
    if hashlib.sha256(data).hexdigest() != A1_ID:
        raise ValueError("Wrong frozen model")
    w = np.frombuffer(data, "<f4", offset=16)
    f,h,b,_ = x.shape
    p = np.pad(x,((0,0),(1,1),(1,1),(0,0)),mode="edge")
    d = x-.25*(p[:,2:,1:-1]+p[:,:-2,1:-1]+p[:,1:-1,2:]+p[:,1:-1,:-2])
    low = np.pad(x,((0,0),(0,-h%4),(0,-b%4),(0,0)),mode="edge")
    low = low.reshape(f,(h+3)//4,4,(b+3)//4,4,3).mean((2,4))
    low = low.repeat(4,axis=1).repeat(4,axis=2)[:,:h,:b]
    z = np.concatenate([x,d,low],-1)
    a = np.maximum(0.,z@w[:108].reshape(12,9).T + w[108:120])
    c = np.maximum(0.,a@w[120:264].reshape(12,12).T + w[264:276])
    y = x+c@w[276:312].reshape(3,12).T+w[312:315]
    return dict(raw=x,detail=d,context=low,first=a,mix=c,Y=y.clip(0.,1.))


def a1(x):
    return _layers(x)["Y"]


def a1_trace():
    x = _legacy().edge()["x"]
    records = []
    for k in range(5):
        layers = _layers(np.pad(x,((0,0),(0,0),(k,4-k),(0,0)),mode="edge"))
        cur = {name:value[:,:,k:k+48] for name,value in layers.items()}
        if k == 0:
            ref = cur
        records.append({name:float(np.max(np.abs(value-ref[name]))) for name,value in cur.items()})
    return records


def _infer(fn, x):
    x = np.ascontiguousarray(x, dtype=np.float32)
    y = np.asarray(fn(x))
    if x.shape != y.shape or not np.isfinite(y).all():
        raise ValueError("Invalid measured output")
    return y


def _old(fn):
    metrics = _legacy()
    d = metrics.edge()
    x = d["x"]
    batch = np.concatenate([np.pad(x,((0,0),(0,0),(k,4-k),(0,0)),mode="edge")
                            for k in range(5)])
    result = []
    for k,y in enumerate(np.split(_infer(fn,batch),5)):
        measured = metrics.edge_score(d,y[:,:,k:k+48])
        result.append({n:v for n,v in measured.items() if not n.startswith("profile")})
    return result


def _luma(x):
    return .2126*x[...,0]+.7152*x[...,1]+.0722*x[...,2]


def _cases(n):
    v,u = np.indices((n,n))-(n-1)/2
    scenes,dist,names = [],[],[]
    for name,(a,b) in COLORS.items():
        for direction,d in (("x",u),("y",v),("diag",(u+v+.5)/np.sqrt(2))):
            for sign in (1,-1):
                names.append(f"{name}:{direction}:{sign}")
                dist.append(sign*d)
                scenes.append(np.where((sign*d>0)[...,None],b,a))
    return names,np.array(scenes,dtype="f"),np.array(dist)


def _halos(y, x, d):
    # Subtract each side's own plateau error, before separating polarities.
    err = _luma(y)-_luma(x)
    band = np.abs(d)<=6
    length = band.sum((1,2)) / 12
    sides = []
    for sign in (-1,1):
        far = d*sign>6
        bias = (err*far).sum((1,2))/far.sum((1,2))
        sides.append(np.where((d*sign>0)&band,err-bias[:,None,None],0.))
    pos,neg = (np.maximum(s*(sides[0]+sides[1]),0.) for s in (1,-1))
    fields = [pos.max((1,2)),neg.max((1,2)),
              (pos>THRESHOLD).sum((1,2))/length,(neg>THRESHOLD).sum((1,2))/length,
              (pos**2).sum((1,2)),(neg**2).sum((1,2))]
    fields += [np.maximum(s*a,0.).max((1,2)) for a in sides for s in (1,-1)]
    return np.column_stack(fields).round(9).tolist()


def _slow(fn):
    # Integrate a continuously moving ideal vertical edge over the pixel footprint.
    col = np.arange(48)[None,:]
    centers = 20+np.arange(33)[:,None]/8
    coverage = np.clip(col+1-centers,0.,1.)[...,None]
    labels,frames = [],[]
    for name,(a,b) in COLORS.items():
        for start,end in ((a,b),(b,a)):
            labels.append(name+("+" if start==a else "-"))
            rgb = start+coverage*(np.array(end)-start)
            frames.append(np.repeat(rgb[:,None],16,axis=1))
    batch = np.concatenate(frames).astype("f")
    output = np.split(_infer(fn,batch),len(frames))
    records = []
    for label,x,y in zip(labels,np.split(batch,len(frames)),output):
        target = _luma(x[:,4:-4]).mean(1)
        residual = _luma(y[:,4:-4]).mean(1)-target
        left,right = residual[:,:8].mean(1),residual[:,-8:].mean(1)
        residual -= left[:,None]+(right-left)[:,None]*coverage[...,0]
        # Sample residuals in continuous edge coordinates, excluding outer image boundaries.
        profile = np.stack([np.interp(c+np.arange(-6,7),np.arange(48)+.5,r)
                            for c,r in zip(centers[:,0],residual)])
        signs = np.sign(profile)*(np.abs(profile)>THRESHOLD)
        switches = int((signs[1:]*signs[:-1]<0).sum())
        samples = int(signs[1:].size)
        records.append(dict(case=label,input_change=float(abs(np.diff(target,axis=0)).mean()),
                switches=switches, transitions=samples, frequency=switches/samples,
                dark_to_bright=int(((signs[1:]>0)&(signs[:-1]<0)).sum()),
                bright_to_dark=int(((signs[1:]<0)&(signs[:-1]>0)).sum()),
                model_flicker=float(abs(np.diff(profile,axis=0)).mean()),
                phase_range=float(np.ptp(profile,axis=0).max()),profile_samples=int(profile.size)))
    return records


def sweep(fn):
    """fn accepts independent unmasked FHWC FP32 images. The first list entry is phase (0,0)."""
    names,x,d = _cases(36)
    shifts = [(i,j) for j in range(4) for i in range(4)]+[(4,0),(0,4),(4,4)]
    rows = []
    area = (slice(None),slice(6,-6),slice(6,-6))
    for i,j in shifts:
        img = np.pad(x,((0,0),(j,4-j),(i,4-i),(0,0)),mode="edge")
        y = _infer(fn,img)[:,j:j+36,i:i+36]
        if not rows:
            ref = y.copy()
        delta = np.abs(y-ref)
        # Same physical interior after undoing each whole-pixel shift.
        inside = delta[area]
        border = np.ones((36,36),dtype=bool)
        border[6:-6,6:-6] = False
        halos = _halos(y[area],x[area],d[area])
        rows.append(dict(dx=i,dy=j,n=int(inside.size),
            p95=float(np.percentile(inside,95)),p99=float(np.percentile(inside,99)),
            maximum=float(inside.max()),mean=float(inside.mean()),
            fraction=float((inside>THRESHOLD).mean()),border_max=float(delta[:,border].max()),
            halos=halos))
    return dict(old=_old(fn),cases=names,columns=ROW,shifts=rows,
                phase_max=max(r["maximum"] for r in rows[:16]),
                period_max=max(r["maximum"] for r in rows[16:]),
                bright_peak=max(h[0] for r in rows for h in r["halos"]),
                dark_peak=max(h[1] for r in rows for h in r["halos"]),
                subpixel=_slow(fn))
