"""Veil paired single-thread CPU benchmark. No model is loaded on import."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

THREADS = ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS")
if __name__ == "__main__":
    sys.dont_write_bytecode = True
    for k in THREADS:
        os.environ[k] = "1"
import numpy as np

D = Path(__file__).resolve().parent
OUT = D/"evidence/veil.json"
scene = SimpleNamespace(**runpy.run_path(str(D/"veil_scene.py")))
EPS = scene.EPS
BASE = ("V3","shield","settle","ochre","axial")
BAND = ("sector","canal","ellipse","quartz")
NAMES = [*BASE,*BAND]
LOCK = "b85cb57907ca44ce495be5c4bc07e9d04fa77699d0fc8fe2c37014b7c48b146f"
CODES = ("raw","fp16_rgb8")
L = np.array([.2126,.7152,.0722])


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources():
    files = ["veil.py","veil_scene.py","bandmodel.py","bandbasis.py","bandplan.py",
             "recoverymodel.py","residualmodel.py","echomodel.py","tonalmodel.py","tonaltrain.py",
             "jointmodel.py","jointfit.py","flowmodel.py","../eksen/axis.py","../omuz/candidates.py",
             "../koruma/quiet/quiet.py","../eksen/evidence/fit.json","../eksen/evidence/joint.json"]
    files.extend("evidence/"+n+".json" for n in ("weights","gradweights","residualweights",
                 "jointweights","tonalfit","tonalanchor","agreementfit","bandfit"))
    return {k:sha(D/k) for k in files}


def load_path(name):
    # Older controls import 'candidates' and set thread variables. Restore the
    # parent interpreter even if the selected module cannot be loaded.
    path, write = sys.path[:], sys.dont_write_bytecode
    env = {k:os.environ.get(k) for k in THREADS}
    alias = sys.modules.pop("candidates",None)
    try:
        sys.dont_write_bytecode = True
        return SimpleNamespace(**runpy.run_path(str((D/name).resolve())))
    finally:
        sys.path[:] = path
        sys.dont_write_bytecode = write
        sys.modules.pop("candidates",None)
        if alias is not None:
            sys.modules["candidates"] = alias
        for k,v in env.items():
            if v is None:
                os.environ.pop(k,None)
            else:
                os.environ[k] = v


def load_models():
    models = [load_path(k) for k in ("../koruma/quiet/quiet.py","../eksen/axis.py","recoverymodel.py",
                                     "tonalmodel.py","flowmodel.py","bandmodel.py")]
    return SimpleNamespace(**dict(zip(("q","shield","settle","ochre","axial","band"),models,strict=True)))


def warp(z, motion):
    h,w = motion.shape[:2]
    if not motion.any():
        return z
    y,x = np.indices((h,w))
    sx = np.clip(x+motion[...,0],0.,w-1.)
    sy = np.clip(y+motion[...,1],0.,h-1.)
    j,i = sx.astype(int),sy.astype(int)
    extra = (1,)*(z.ndim-2)
    a,b = ((v-u).reshape(h,w,*extra) for v,u in ((sx,j),(sy,i)))
    def linear(r):
        return (1.-a)*z[r,j]+a*z[r,np.minimum(j+1,w-1)]
    return (1.-b)*linear(i)+b*linear(np.minimum(i+1,h-1))


def prepare(x, op, slot, mv, prev, q, goal):
    first = q.model(x,op)
    second = q.model(first,op) if prev is None or goal else None
    old = [first-x,second-first] if prev is None else [warp(z,mv) for z in prev]
    p = q.sat(x+old[0]) if slot else first
    b = q.model(p,op) if slot else q.sat(p+old[1])
    saved = old.copy()
    saved[slot] = b-p if slot else p-x
    trust = np.ones(x.shape[:2])
    args = (x,p,b,None,slot,old[1-slot],old[slot],trust,np.zeros_like(trust),mv)
    for v in args:
        if isinstance(v,np.ndarray):
            v.flags.writeable = False
    return args,saved,q.model(second,op) if goal else None


def digest(t):
    h = hashlib.sha256()
    for a in t:
        h.update(np.ascontiguousarray(a) if isinstance(a,np.ndarray) else repr(a).encode())
    return h.digest()


def display(t, models, check):
    assert t[3] is None and all(not v.flags.writeable for v in t if isinstance(v,np.ndarray))
    key = digest(t)
    values = {k:getattr(models,k).batch(t)[k] for k in BASE[1:]}
    extra = models.band.batch(t)
    assert tuple(extra) == BAND and digest(t) == key
    if check:
        fake = np.broadcast_to([.013,-.024,.062],t[0].shape)
        probe = models.band.batch((*t[:3],fake,*t[4:]))
        assert tuple(probe) == BAND
        for k in BAND:
            np.testing.assert_array_equal(extra[k],probe[k])
        assert digest(t) == key
    # Never expose the V3 result or the target to a display model.
    y = np.stack((t[2]+models.q.boost(*t[:3]),*values.values(),*extra.values()),axis=2)
    assert y.shape == (*t[0].shape[:2],len(NAMES),3)
    assert np.isfinite(y).all() and y.min() >= -EPS and y.max() <= 1.+EPS
    return key,y


def stream(images, motion, op, phase, models, want_target):
    prior = None
    frames, targets = [],[]
    inputs = hashlib.sha256()
    for i,(image,mv) in enumerate(zip(images,motion,strict=True)):
        t,prior,target = prepare(image,op,(phase+i)%2,mv,prior,models.q,want_target)
        key,y = display(t,models,i in (scene.WARM+1,scene.WARM+2))
        inputs.update(key)
        frames.append(y)
        if want_target:
            targets.append(target)
    return np.stack(frames),np.stack(targets) if want_target else None,inputs.hexdigest()


def patch(error):
    # Signed channel averages, followed by RMS across channels. Return values
    # indexed by the upper left corner, but report centre coordinates.
    k = scene.PATCH
    z = np.pad(error,((0,0),(1,0),(1,0),(0,0),(0,0)))
    np.cumsum(z,axis=1,out=z)
    np.cumsum(z,axis=2,out=z)
    avg = (z[:,k:,k:] - z[:,k:,:-k] - z[:,:-k,k:] + z[:,:-k,:-k])/(k*k)
    return np.sqrt(np.mean(avg**2,axis=-1))


def extrema(group, field, values, coords, case):
    if not len(values):
        return
    for suffix,z in (("",values),("_growth",values-values[:,:1])):
        key = field+suffix
        ids = z.argmax(0)
        t,y,x = coords[ids].T
        i = ids,np.arange(len(ids))
        row = np.stack((z[i],values[ids,0],values[i],np.full_like(t,case),t,x,y),axis=1)
        if key in group:
            row = np.where((row[:,:1] > group[key][:,:1]),row,group[key])
        group[key] = row


def opponent(z):
    return z[...,(0,2)]-z[...,1:2]


def events(rows, e, valid, global_stats, idx):
    # A paired step requires an open centre in both frames. A final still step
    # requires an unchanged raw input in two consecutive frames.
    points = np.argwhere(valid)
    t,y,x = points.T
    assert len(t) and t.min() > 0
    difference = e[t,y,x]-e[t-1,y,x]
    rgb = abs(difference).max(-1)
    colour = abs(opponent(difference)).max(-1)
    rows["steps"] = len(t)
    for name,z in (("step",rgb),("colour",colour)):
        stable = z[:,:1] < EPS
        added = stable & (z > 1.+EPS)
        rows["stable_"+name] = int(stable.sum())
        rows["new_"+name] = added.sum(0).tolist()
        assert rows["new_"+name][0] == 0
        extrema(global_stats,name,z,points,idx)
        if added.any():
            extrema(global_stats,"new_"+name,z*added,points,idx)


def compare(fig,blank,target,true_motion,zones,raw,idx,peaks):
    err = fig-target[:,:,:,None,:]
    dt = np.empty_like(err)
    dt[0] = 0.
    for i in range(1,len(err)):
        dt[i] = err[i]-warp(err[i-1],true_motion[i])
    box = patch(err)
    temporal = patch(dt)
    k = scene.PATCH//2
    m = scene.MARGIN+k
    full = np.zeros_like(zones["all"])
    full[:,m:-m,m:-m] = True
    paired = fig-blank
    rows = {}
    for name,mask in zones.items():
        points = np.argwhere(mask)
        e, change = err[mask],dt[mask]
        n = len(e)
        assert n
        averages = abs(e).mean((0,2))
        colour = abs(opponent(e))
        row = rows[name] = dict(n=n,mae=averages.tolist(),rgb=np.sqrt((e**2).mean((0,2))).tolist(),
                                temporal=np.sqrt((change**2).mean((0,2))).tolist(),
                                rg=colour[...,0].mean(0).tolist(),bg=colour[...,1].mean(0).tolist(),
                                luma=abs(e@L).mean(0).tolist())
        top = peaks.setdefault(name,{})
        extrema(top,"pixel",abs(e).max(-1),points,idx)
        extrema(top,"colour",colour.max(-1),points,idx)
        counts = np.bincount(points[:,0])
        ticks = np.flatnonzero(counts)
        bounds = counts.cumsum()[ticks]-counts[ticks]
        framepoints = np.stack((ticks,np.full_like(ticks,-1),np.full_like(ticks,-1)),axis=1)
        for metric,z in (("frame",e),("time_frame",change)):
            power = np.add.reduceat(np.mean(z*z,-1),bounds,axis=0)
            extrema(top,metric,np.sqrt(power/counts[ticks,None]),framepoints,idx)
        square = np.argwhere(mask & full)
        t,y,x = square.T
        row["patches"] = len(t)
        for metric,z in (("patch",box),("time_patch",temporal)):
            extrema(top,metric,z[t,y-k,x-k],square,idx)
        if name in ("clear","reveal","final_wall"):
            p = abs(paired[mask])
            pix = p.max(-1)
            row["trail"] = p.mean((0,2)).tolist()
            row["new_area"] = ((pix[:,:1] <= 2.+EPS) & (pix > 2.+EPS)).sum(0).tolist()
            extrema(top,"trail",pix,points,idx)
    clear = zones["clear"]
    events(rows["clear"],paired,clear & np.roll(clear,1,axis=0),peaks.setdefault("clear_steps",{}),idx)
    still = zones["final"] & (raw == np.roll(raw,1,axis=0)).all(-1)
    assert np.array_equal(still,zones["final"])
    events(rows["final"],fig,still,peaks.setdefault("final_steps",{}),idx)
    return rows


def score(current,empty,real,zones,images,idx,peaks):
    fig,goal,inputs = current
    wall,_,blank = empty
    np.testing.assert_array_equal(fig[:scene.WARM],wall[:scene.WARM])
    rec = dict(inputs=inputs,blank=blank,frames=len(fig),
               target=hashlib.sha256(goal).hexdigest(),controls=digest((fig[...,:5,:],wall[...,:5,:])).hex(),
               outputs=digest((fig,wall)).hex())
    for code in CODES:
        def encode(x):
            return 255.*x if code=="raw" else np.rint(255.*x.astype(np.float16).astype(float))
        rec[code] = compare(encode(fig),encode(wall),encode(goal),real,zones,images,idx,peaks[code])
    return rec


def run():
    pins = sources()
    check = scene.check()
    assert check["sha256"] == LOCK
    models = load_models()
    cases,peaks = {},{c:{} for c in CODES}
    for w,h in scene.SIZES:
        for rate in scene.RATES:
            images,wall,guides,blank,zones = scene.draw(w,h,rate)
            for op in scene.NETWORKS:
                for phase in scene.PHASES:
                    for guide in scene.GUIDES:
                        key = f"{w}x{h}/{rate}/{op}/{phase}/{guide}"
                        current = stream(images,guides[guide],op,phase,models,True)
                        empty = stream(wall,blank[guide],op,phase,models,False)
                        cases[key] = score(current,empty,guides["dominant"],zones,images,len(cases),peaks)
                        del current, empty
            print(w,h,rate,"verified",flush=True)
    for groups in peaks.values():
        for group in groups.values():
            for field,z in group.items():
                group[field] = [[float(a),float(b),float(c),int(i),int(t),int(x),int(y)]
                                for a,b,c,i,t,x,y in z]
    assert pins == sources() and check == scene.check()
    return dict(sha256=pins,scene=check,names=NAMES,numpy=np.__version__,cases=cases,peaks=peaks)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true",help="Repeat every case and compare without writing")
    args = parser.parse_args()
    result = run()
    if args.check:
        assert result == json.loads(OUT.read_text())
        print("veil.json matched")
    else:
        OUT.write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n")
        print(OUT)
