"""Frozen routes. No game run, fitting or access to holdout captures."""
from pathlib import Path
import sys,gzip,json
import numpy as np
import torch
import fast,spatial,radiance,game_target,identity
from game.proof import codes,floats
from taa import route6
from identity import digest,sha,read,encode

NAMES=("r17","r25","r27","r28","r29","r30")
SOURCES=("g32","r17")
LEVELS=("easy","fence")
PIN="9a8b1bebc248e8b859cb0ea879b504c9dcac62c55418ab005c7d68dc97cd5a02"


def locate(group,level,record):
    if group not in SOURCES or level not in LEVELS:
        raise ValueError("only the registered frames")
    if group=="g32":
        folder,_=route6.historic(group,level)
    else:
        root=radiance.WORK/"taa/work"
        entries=[p for p in root.glob(level+"-*/run") if (p/"frames.csv").is_file()
                 and sha(p/"frames.csv")==record["identity"]["trace"]]
        if len(entries)!=1:
            raise ValueError("no unique registered R17 capture")
        folder=entries[0]
    if not route6.complete(record["frames"]) or sha(folder/"frames.csv")!=record["identity"]["trace"]:
        raise ValueError("trace or coverage")
    if record["identity"]["model"]!=read(folder/"run.json")["model"]:
        raise ValueError("wrong live model")
    return folder


def inputs(folder,frame):
    arrays={}
    h,w=180,320
    for key in "XDBTUYZP":
        path=folder/(str(frame["frame"])+key+".rgba")
        if path.is_symlink() or sha(path)!=frame["hashes"][key]:
            raise ValueError("changed capture")
        scale=2 if key in "TU" else 1
        arrays[key]=np.fromfile(path,"u1").reshape(h*scale,w*scale,4)[::-1,:,:3]
    for a,b in ("XD","XB","TU","ZP"):
        if not np.array_equal(arrays[a],arrays[b]):
            raise ValueError("mismatched RGB pair")
    x=floats(arrays["X"])
    t=floats(arrays["T"]).reshape(h,2,w,2,3).mean((1,3))
    lum=np.pad(game_target._luma(x),1,mode="edge")
    edge=np.ptp(np.lib.stride_tricks.sliding_window_view(lum,(3,3)),axis=(-1,-2))>=.1
    if not 64<=int(edge.sum())==frame["edge_n"]<=h*w-64:
        raise ValueError("invalid edge support")
    return x,t,edge


def models():
    nets={}
    metadata={}
    for name in NAMES:
        path=radiance.HERE/"models"/(name+".lnr")
        net=radiance.load(path)
        if net.version!=13:
            raise ValueError("not a two-expert model")
        weights={k:digest(torch.nn.utils.parameters_to_vector(getattr(net,k).parameters()).detach().numpy().tobytes())
                 for k in ("direct","film","measure")}
        nets[name]=net
        metadata[name]=dict(sha=sha(path),**weights)
    controls={}
    for name in ("s32","g32","F"):
        path=identity.ROOT/"models/fast.g2" if name=="F" else identity.candidate(name)[1]
        controls[name]=(fast.decode if name=="F" else spatial.decode)(path.read_bytes())
        metadata[name]=dict(sha=sha(path))
    return nets,controls,metadata


def metric(y,t,x,edge):
    values=game_target._metrics(y,t,edge)
    bands=route6.detail(y,t)
    return dict(values,**bands,effect=float(abs(y-x).mean(dtype="d")))


def endpoint(y,x):
    return floats(codes((x+y[0].permute(1,2,0).numpy()).clip(0,1)))


def attribution(measured,raw,film,direct):
    excess=measured-raw
    return dict(excess=excess,vs_film=measured-film,vs_direct=measured-direct,
                film_residual=film-raw,direct_residual=direct-raw,
                film_fraction=(measured-film)/excess if excess>0 else None,
                direct_fraction=(measured-direct)/excess if excess>0 else None)


@torch.no_grad()
def measure(folder,frame,nets,controls,metadata):
    x,t,edge=inputs(folder,frame)
    q=radiance.tensor(x[None])
    values={"X":metric(x,t,x,edge)}
    for name,net in controls.items():
        pred=floats(codes(spatial.predict(net,x[None])[0]))
        values[name]=metric(pred,t,x,edge)
    estimates={}
    for name,net in nets.items():
        gate=net.weight(q)
        if not 0<=gate.item()<=1:
            raise ValueError("invalid gate")
        key=metadata[name]["film"],metadata[name]["direct"]
        if key not in estimates:
            a=net.layers(q,torch.zeros_like(gate))[-1]
            b=net.layers(q,torch.ones_like(gate))[-1]
            estimates[key]=metric(endpoint(a,x),t,x,edge),metric(endpoint(b,x),t,x,edge)
        film,direct=estimates[key]
        output=floats(codes(radiance.infer(net,x[None])[0]))
        row=metric(output,t,x,edge)
        if gate.item() in (0.,1.) and row!=(direct if gate.item() else film):
            raise ValueError("gate end point mismatch")
        values[name]=row
        values[name+"_film"]=film
        values[name+"_direct"]=direct
        values[name+"_gate"]=float(gate.item())
    for name in ("X","s32","g32","F","r17"):
        if abs(values[name]["mae"]-frame["scores"][name]["mae"])>1e-7:
            raise ValueError("reference score changed: "+name)
    return dict(frame=frame["frame"],tick=frame["tick"],x=frame["hashes"]["X"],t=frame["hashes"]["T"],
                edge_n=int(edge.sum()),values=values)


def report(values):
    return {k:attribution(values[k]["mae"],values["X"]["mae"],values[k+"_film"]["mae"],
                    values[k+"_direct"]["mae"]) for k in NAMES}


def run():
    torch.set_num_threads(1)
    path=Path(route6.__file__).parent/"evidence/taa.json"
    if sha(path)!=PIN:
        raise ValueError("wrong Taa manifest")
    src=read(path)
    nets,controls,metadata=models()
    groups={}
    for group in SOURCES:
        rows={}
        for level in LEVELS:
            record=src["groups"][group]["levels"][level]
            folder=locate(group,level,record)
            frames=[measure(folder,f,nets,controls,metadata) for f in record["frames"]]
            rows[level]=dict(frames=frames,mean=route6.average([f["values"] for f in frames]))
        avg=route6.average([v["mean"] for v in rows.values()])
        groups[group]=dict(levels=rows,mean=avg,attribution=report(avg))
        print(group,[(name,round(avg[name]["mae"],6)) for name in ("X","F","s32","g32")])
        for k in NAMES:
            print(k,*[round(avg[n]["mae"],6) for n in (k,k+"_film",k+"_direct")],
                  [round(f["values"][k+"_gate"],5) for r in rows.values() for f in r["frames"]],flush=True)
    return dict(script=sha(__file__),manifest=PIN,models=metadata,groups=groups,
                methods={m.__name__:sha(m.__file__) for m in (radiance,game_target,route6,spatial,fast)},
                acceptance=False,offline=True,training=False,ci=None)


if __name__=="__main__":
    path=Path(sys.argv[1])
    if path.exists():raise FileExistsError(path)
    data=run()
    with path.open("xb") as f:
        f.write(gzip.compress(encode(data),mtime=0))
