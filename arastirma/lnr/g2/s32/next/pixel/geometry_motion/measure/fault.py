"""P07m full-frame replay and signed second-age decomposition. No fitting."""
import argparse
from pathlib import Path
import numpy as np
import torch
import contextnet, fit2, light32, pnet
from benefit import base, measure as meter
from identity import sha
from measure2 import _luma, _mean

P = pnet.HERE
P07 = P / "models/p07m.lnr"
REPLAY = P / "assess/results/p07m.json.gz"
ORDER = (*contextnet.NEAR, *contextnet.FAR, (-24,7), (24,-7), (8,24), (-8,-24),
         (-23,-17), (23,17), (21,-21), (-21,21))


def checked():
    if (sha(P07) != "e7f694da96ac23a230699f875fb716ba4e001dda86ac7e4b09e98695aba5605e"
        or sha(REPLAY) != "b7bd41684a149976c4a6e81082dd07d5a332e765b661d656a326aa48cc21b7ea"):
        raise ValueError("P07m replay identity")
    return base.load(REPLAY)


def residual(y, y0, t, t0, direction):
    """Physical twin change. Keep absolute errors for low-contrast samples."""
    delta = (y-y0) - (t-t0)
    norm = np.linalg.norm(direction, axis=-1)
    ok = norm >= .02
    u = direction[ok] / norm[ok, None]
    s = (delta[ok]*u).sum(-1)
    return dict(n=int(ok.size), defined=int(ok.sum()),
                forward=_mean(np.maximum(s, 0)), reverse=_mean(np.maximum(-s, 0)),
                perpendicular=_mean(np.linalg.norm(delta[ok] - s[:, None]*u, axis=-1)),
                absolute=_mean(abs(delta)), luma=_mean(abs(_luma(delta))))


def views(scene, y, y0):
    """Additional breakdown. Does not replace measure2._traces."""
    d = scene.d
    direction = scene.old - d["t0"]
    status = np.linalg.norm(d["mv"], axis=-1) <= .05
    def part(sel):
        mask = sel & ~d["hud"]
        return residual(y[mask], y0[mask], d["t"][mask], d["t0"][mask], direction[mask])
    return {key:{name:part(sel & kind) for name,kind in
                 (("static",status), ("moving",~status), ("changed",d["changed"]))}
            for key,sel in scene.groups.items() if key.startswith("age")}


def signed(y, y0, direction):
    return ((y-y0)*direction).sum(-1)/np.maximum(np.linalg.norm(direction,axis=-1),.02)


def neighbors(d, pixel):
    k,i,j = pixel
    _,h,w = d["depth"].shape
    out=[]
    for dx,dy in ORDER:
        p = k,min(max(i+dy,0),h-1),min(max(j+dx,0),w-1)
        out.append(dict(offset=[dx,dy], x=d["x"][p].tolist(), x0=d["x0"][p].tolist(),
                        depth_delta=float(d["depth"][p]-d["depth"][pixel]),
                        flow_delta=(d["mv"][p]-d["mv"][pixel]).tolist()))
    return out


@torch.no_grad()
def trace(net, scene):
    d = scene.d
    a,b = scene.x,scene.x0
    direction = scene.old-d["t0"]
    sel = ((scene.age==2) & ~d["changed"] &
           (np.max(abs(d["t"]-d["t0"]),axis=-1)<=1e-5) &
           (np.linalg.norm(direction,axis=-1)>=.02))
    if sel.sum() < 64:
        raise ValueError("insufficient second-age support")
    f,g = (pnet.features(pnet.r.tensor(x)).permute(0,2,3,1) for x in (a,b))
    p,q = ({k:v.numpy() for k,v in net.parts(t).items()} for t in (f,g))
    raw = a+p["delta"], b+q["delta"]
    clipped = tuple(x.clip(0,1) for x in raw)
    y,y0 = (meter.code(x,scene.mode) for x in clipped)
    err = signed(y,y0,direction)
    top = tuple(map(int,np.unravel_index(np.argmin(np.where(sel,err,np.inf)),sel.shape)))
    d0 = direction[sel]
    peak_id = int(np.argmin(err[sel]))
    t = [v[sel] for v in (a,b)]
    def row(x1,x2):
        e = signed(x1,x2,d0)
        return dict(forward=_mean(np.maximum(e,0)), reverse=_mean(np.maximum(-e,0)),
                    p95=float(np.percentile(np.maximum(-e,0),95)), at_peak=float(e[peak_id]))
    stages = {"X":row(*t)}
    for name in ("film","direct","free"):
        stages[name] = row(t[0]+p[name][sel], t[1]+q[name][sel])
    stages["mix_no_free"] = row(*(t[i]+z["film"][sel]+z["gate"][sel]*
                                (z["direct"][sel]-z["film"][sel]) for i,z in enumerate((p,q))))
    stages["tie_gate"] = row(*(t[i]+z["film"][sel]+q["gate"][sel]*
                                (z["direct"][sel]-z["film"][sel])+z["free"][sel]
                                for i,z in enumerate((p,q))))
    # Feature swaps localize the error. Neither twin nor labels are a runtime input.
    for name,channels in (("tie_near",slice(6,12)), ("tie_far",slice(12,24)),
                          ("tie_chroma",slice(12,18)), ("tie_tail",slice(18,21)),
                          ("tie_peak",slice(21,24)), ("tie_support",slice(24,25)),
                          ("tie_far_support",slice(12,27))):
        z = f[sel].clone()
        z[:,channels] = g[sel][:,channels]
        stages[name] = row(t[0]+net.parts(z)["delta"].numpy(),raw[1][sel])
    for key,pair in (("rgb",raw),("clipped",clipped),("output",(y,y0))):
        stages[key] = row(*(x[sel] for x in pair))
    old = scene.score(y,y0)
    if old["values"]["reverse2"] != stages["output"]["reverse"]:
        raise ValueError("legacy projection mismatch")
    point = dict(frame_y_x=top, age=int(scene.age[top]), old=scene.old[top].tolist(),
                 target=d["t"][top].tolist(), direction=direction[top].tolist(),
                 unit=(direction[top]/np.linalg.norm(direction[top])).tolist(),
                 taps=neighbors(d,top), x=a[top].tolist(), x0=b[top].tolist(),
                 y=y[top].tolist(), y0=y0[top].tolist(), depth=float(d["depth"][top]),
                 mv=d["mv"][top].tolist(), features=f[top].tolist(), twin_features=g[top].tolist(),
                 parts={k:v[top].tolist() for k,v in p.items()},
                 twin_parts={k:v[top].tolist() for k,v in q.items()})
    return dict(stages=stages, peak=point, n=int(sel.sum()), frames=len(a),
                views=views(scene,y,y0), score=old)


def run():
    torch.set_num_threads(1)
    package = checked()
    net = pnet.load(P07)
    rows = {}
    for split,paths in [("opened",base.legacy("light32")[0]),
                        ("dev",light32.verify("dev",base.RAY.parents[1]/"s32-probe/light/data/dev"))]:
        for mode in meter.MODES:
            dst = rows[split+"_"+mode] = {}
            for path in paths:
                r = trace(net,meter.Scene(fit2.npz(path),mode))
                if split == "opened":
                    saved = package["sets"]["light32_"+mode]["rows"][path.stem]["Y"]
                    if r["score"] != saved:
                        raise ValueError("different full-frame P07m replay")
                dst[path.stem] = dict(sha=sha(path),**r)
            print(split,mode,{k:float(np.mean([r["stages"][k]["reverse"] for r in dst.values()]))
                              for k in r["stages"]},flush=True)
    return dict(model=sha(P07),source=sha(__file__),regression_only=True,rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    base.save(parser.parse_args().out,run())
