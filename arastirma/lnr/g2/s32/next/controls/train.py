"""Train matched controls on the eight field training assets only."""
import argparse
from pathlib import Path
import numpy as np
import torch

import evaluate2,fast,fit2,identity,learn32,phase2,spatial
from field import probe,stage
from identity import sha,digest,atomic,read

SEEDS=(391,947,2027)
KINDS=("refit","pixel","s32")
MODELS=Path(__file__).resolve().parent/"models"


def setup():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)


def source():
    return {Path(m).name:sha(m) for m in (stage.__file__,probe.__file__,fit2.__file__,
                                        spatial.__file__,learn32.__file__,__file__)}


def training():
    data=[]
    hashes={}
    for index,name in enumerate(probe.FAMILIES["train"]):
        d=stage.sequence("train",index)
        row=(d["x"],d["t"],~d["hud"],np.isin(d["age"],[1,2]))
        data.append(row)
        hashes[name]=digest(b"".join(v.tobytes() for v in row))
    return data,hashes


def color_fit(data):
    gram=np.zeros((4,4))
    rhs=np.zeros((4,3))
    for x,t,valid,_ in data:
        a=x[valid].astype("d")
        v=np.column_stack([a,np.ones(len(a))])
        gram+=v.T@v
        rhs+=v.T@t[valid].astype("d")
    return np.linalg.solve(gram,rhs)


def trial(data,kind,seed,private,models,cfg):
    folder=private/f"{kind}-{seed}"
    tag=folder.name
    config=dict(cfg,kind=kind,seed=seed)
    torch.manual_seed(seed)
    rng=np.random.default_rng(seed)
    net=fit2.make(kind)
    initial=fit2.digest(net)
    opt=torch.optim.Adam(net.parameters(),lr=.003)
    start,curve,order=0,[],[]
    if folder.exists():
        state=learn32.verify_checkpoint(folder,config)
        net.load_state_dict(state["model"])
        opt.load_state_dict(state["adam"])
        rng.bit_generator.state=state["rng"]
        torch.set_rng_state(state["torch"])
        start,curve,order=(state[k] for k in ("step","curve","order"))
        if start!=len(order) or not 1<=start<=400:
            raise ValueError("checkpoint order")
    else:
        folder.mkdir(parents=True)
    for i in range(start+1,401):
        x,t,m,a=fit2.sample(data,rng,False)
        order.append(digest(x.numpy().tobytes()+t.numpy().tobytes()))
        opt.zero_grad()
        loss,info=fit2.objective(net(x),t,m,a,"")
        loss.backward()
        grad=torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        if i==1 or i%40==0:
            curve.append(dict(step=i,loss=loss.item(),grad=grad.item(),terms=info))
            learn32.save_checkpoint(folder,dict(config=config,model=net.state_dict(),adam=opt.state_dict(),
               step=i,curve=curve,rng=rng.bit_generator.state,torch=torch.get_rng_state(),order=order))
    final=fit2.digest(net)
    if final==initial:
        raise ValueError("no training")
    if isinstance(net,spatial.Net):
        path=models/(tag+".g2")
        spatial.export(net,path)
        check=spatial.decode(path.read_bytes())
    else:
        path=models/(tag+".npz")
        if not path.exists():
            np.savez(path,**{k:v.numpy() for k,v in net.state_dict().items()})
        check=load_net(path,kind)
    if fit2.digest(check)!=final:
        raise ValueError("export mismatch")
    return dict(name=tag,initial=initial,final=final,curve=curve,order=digest("".join(order).encode()),
                checkpoint=sha(folder/"last.pt"),file=path.name,sha256=sha(path))


def load_net(path,kind):
    net=fit2.make(kind)
    net.load_state_dict({k:torch.from_numpy(v) for k,v in fit2.npz(path).items()})
    return net.eval()


def fit(private,models):
    setup()
    if models.exists() and (models/"training.json").exists():
        return verified(models)
    models.mkdir(parents=True,exist_ok=True)
    data,hashes=training()
    cfg=dict(sources=source(),train=hashes,steps=400,lr=.003,batch=4,side=24,clip=1.)
    matrix=color_fit(data)
    rows={}
    for seed in SEEDS:
        for kind in KINDS:
            r=trial(data,kind,seed,private,models,cfg)
            rows[r["name"]]=r
            print(r["name"],r["final"][:12],r["order"][:12],flush=True)
        if len({rows[f"{kind}-{seed}"]["order"] for kind in KINDS})!=1:
            raise ValueError("unmatched crops")
    summary=dict(config=cfg,color=matrix.tolist(),models=rows)
    atomic(models/"training.json",summary)
    return verified(models)


def verified(models=MODELS):
    d=read(models/"training.json")
    if d["config"]["sources"]!=source() or set(d["config"]["train"])!=set(probe.FAMILIES["train"]):
        raise ValueError("different training recipe")
    expected={f"{kind}-{seed}" for kind in KINDS for seed in SEEDS}
    if set(d["models"])!=expected:
        raise ValueError("missing training run")
    for name,v in d["models"].items():
        if v["file"] not in (name+".g2",name+".npz") or sha(models/v["file"])!=v["sha256"]:
            raise ValueError("bad export")
    return d


def methods(models=MODELS):
    setup()
    d=verified(models)
    w=np.asarray(d["color"])
    if w.shape!=(4,3) or not np.isfinite(w).all():
        raise ValueError("expected affine color weights")
    torch.manual_seed(391)
    random=spatial.Net(32)
    zero=spatial.Net(32)
    for p in zero.parameters():
        p.detach().zero_()
    ctl={"X":lambda x:x,"zero":evaluate2.inference(zero),"random":evaluate2.inference(random),
         "classic":evaluate2.classic,"A1":phase2.a1,
         "color":lambda x:(x@w[:3]+w[3]).clip(0,1).astype("f")}
    ids=dict(A1=phase2.A1_ID,color=digest(w.tobytes()),random=fit2.digest(random),zero=fit2.digest(zero),
             classic=sha(evaluate2.__file__))
    for name,v in d["models"].items():
        path=models/v["file"]
        kind=name.split("-")[0]
        net=spatial.decode(path.read_bytes()) if kind=="s32" else load_net(path,kind)
        if fit2.digest(net)!=v["final"]:
            raise ValueError("parameter digest")
        ctl[name]=evaluate2.inference(net)
        ids[name]=v["sha256"]
    for name in ("s32","g32","n32","fresh"):
        record,path=identity.candidate(name)
        ids[name]=record["sha256"]
        ctl[name]=evaluate2.inference(spatial.decode(path.read_bytes()))
    for name,path,decode in (("F",identity.ROOT/"models/fast.g2",fast.decode),
                      ("q32",identity.HERE/"supplement/q32.g2",spatial.decode)):
        ids[name]=sha(path)
        ctl[name]=evaluate2.inference(decode(path.read_bytes()))
    return ctl,ids


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("private",type=Path)
    ap.add_argument("models",type=Path)
    args=ap.parse_args()
    fit(args.private,args.models)
