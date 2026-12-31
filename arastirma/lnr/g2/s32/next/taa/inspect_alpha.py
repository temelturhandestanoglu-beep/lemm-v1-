"""Independent local verification of normal-resolution RGB vs RGBA redraw."""
import argparse,json,re,subprocess
from pathlib import Path
import numpy as np
import game_target
from game import proof
from identity import sha
if __package__:
    from . import alpha_probe as a,route6 as r
else:
    import alpha_probe as a,route6 as r


def check(root,level):
    path=root/level/"run"
    status=r.validate(path,a.cap.PIN,level,None)
    log=(path/"run.log").read_text()
    bits={str(f)+k:[int(b),int(c)] for f,k,b,c in
        re.findall(r"alpha bits (\d+) ([VDTU]) (\d+) (\d+)",log)}
    if ("LNR loaded "+a.cap.PIN+" r17 " not in log or
            "LNR evaluated "+a.cap.PIN+" " not in log or status["binary"]!=sha(root/"client/neverball")):
        raise ValueError("model chain")
    frames=game_target.assess(path)
    for row in frames:
        i=str(row["frame"])
        arrays={}
        for k in "XDVBTUYZP":
            f=path/(i+k+".rgba")
            row["hashes"][k]=sha(f)
            scale=2 if k in "TU" else 1
            arrays[k]=np.fromfile(f,"u1").reshape(180*scale,320*scale,4)[::-1].copy()
        x,v,d,y,z,p=(arrays[k][...,:3] for k in "XVDYZP")
        raw=subprocess.check_output([root/"cpu",a.cap.MODEL,"320","180"],input=proof.floats(x).tobytes())
        cpu=proof.codes(np.frombuffer(raw,"<f4").reshape(x.shape))
        changed=(x!=y).any(-1)&(y==z).all(-1)&(z==p).all(-1)
        row.update(alpha=r.alpha(arrays),XV_rgb=r.worst(x,v),
            XV_alpha=r.worst(arrays["X"][...,3],arrays["V"][...,3]),
            bits={k:bits[i+k] for k in "VDTU"},expected_max=r.worst(cpu,y),
            center=int(changed[45:135,80:240].sum()),signal=bool(x.max() and arrays["T"].max()))
        row["valid"]=bool(row["valid"] and row["signal"] and row["center"]>=64 and row["expected_max"]<=1
             and row["XV_rgb"]==0 and row["XV_alpha"]>0 and not any(row["alpha"]["max"].values())
             and row["bits"]["D"]==[0,0] and row["bits"]["V"]==[0,8]
             and 64<=row["edge_n"]<=320*180-64)
    return dict(identity=status,frames=frames,complete=r.complete(frames))


def report(levels):
    root=a.ROOT
    original=a.native.sources(a.cap.MODEL,"r17")
    data=a.sources()
    for k,s in data.items():
        if (root/k).read_text()!=s:
            raise ValueError("modified source")
    groups={k:check(root,k) for k in levels}
    return dict(scope="separate local GL alpha diagnostic only",model=a.cap.PIN,
                sources={k:sha(root/k) for k in data},changed=sorted(k for k in data if original[k]!=data[k]),
                tools={Path(p).name:sha(p) for p in (__file__,a.__file__,r.__file__)},
                cpu=sha(root/"cpu"),complete=all(v["complete"] for v in groups.values()),groups=groups)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("levels",nargs="+",choices=a.cap.LEVELS)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    d=report(args.levels)
    with args.out.open("x") as out:
        json.dump(d,out,separators=(",",":"),allow_nan=False)
    for k,q in d["groups"].items():
        for f in q["frames"]:
            print(k,q["complete"],f["frame"],f["bits"],f["XV_alpha"],f["alpha"]["max"],f["expected_max"])
