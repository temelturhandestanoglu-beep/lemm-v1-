"""G32 with fixed sRGB8 round trips and a straight-through estimator."""
from pathlib import Path
import gzip,json,sys
import torch
import numpy as np
import identity as ids
import spatial,fit2,opponent32 as op,learn32,light32
from game.proof import codes,floats

def roundtrip(x):
    clipped=x.clamp(0,1)
    target=torch.from_numpy(floats(codes(clipped.detach().numpy())))
    return target+(clipped-clipped.detach())

def fit(root,out):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    ref=json.loads(gzip.decompress((ids.EV/"opponent.json.gz").read_bytes()))["g32-391"]
    cfg=ref["config"]
    data=learn32.load_data(learn32.paths(root,"train"))
    net=spatial.decode(ids.candidate("s32")[1].read_bytes()).train()
    op.project(net)
    if (cfg["initial"]!=fit2.digest(net) or cfg["data"]!=learn32.data_id(root) or cfg["script"]!=ids.sha(op.__file__)
            or ref["final"]!=ids.candidate("g32")[0]["sha256"]):
        raise ValueError("different baseline")
    torch.manual_seed(391)
    rng=np.random.default_rng(391)
    opt=torch.optim.Adam(net.parameters(),lr=.001)
    fixed=roundtrip(spatial.tensor(light32.neutral()[:,18:42,36:60]))
    seq,curve=[],[]
    out.mkdir(parents=True,exist_ok=False)
    for i in range(1,401):
        x,t,mask,age=fit2.sample(data,rng,False)
        seq.append(ids.digest(x.numpy().tobytes()+t.numpy().tobytes()))
        opt.zero_grad()
        raw=net(roundtrip(x))
        main,_=fit2.objective(roundtrip(raw),t,mask,age,"clip")
        clip=((raw-raw.clamp(0,1)).abs()*mask).sum()/max(1,int(mask.sum())*3)
        neutral=(roundtrip(net(fixed))-fixed).abs().mean()
        line=roundtrip(op.stripes(391,i))
        loss=main+.15*clip+.15*neutral+0.*op.lines(roundtrip(net(line)),line)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        op.project(net)
        if i==1 or i%40==0:
            curve.append(dict(i=i,loss=loss.item(),clip=clip.item(),neutral=neutral.item()))
            learn32.save_checkpoint(out,dict(model=net.state_dict(),adam=opt.state_dict(),step=i,
                curve=curve,rng=rng.bit_generator.state,torch=torch.get_rng_state(),sequence=seq,
                config=dict(control=cfg,mode="srgb8-ste",script=ids.sha(__file__))))
    order=ids.digest("".join(seq).encode())
    if order!=ref["order"]:raise ValueError("crop mismatch")
    spatial.export(net,out/"q32.g2")
    result=dict(script=ids.sha(__file__),config=cfg,order=order,checkpoint=ids.sha(out/"last.pt"),
                curve=curve,sha=fit2.digest(net),control=ref["final"])
    ids.atomic(out/"train.json",result)
    print(result["sha"],order,flush=True)

if __name__=="__main__":
    fit(*map(Path,sys.argv[1:]))
