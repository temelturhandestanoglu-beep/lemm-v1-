"""One-variable G32 rehearsal. Training and development manifests only."""
import argparse
import shutil
from pathlib import Path
import torch
import fit2
import identity as ids
import learn32
import opponent32
import spatial


class Alternating:
    """fit2.sample takes four draws. Its first and third come from Light32."""
    def __init__(self,light,ray):
        if len(light)!=len(ray) or not len(light):
            raise ValueError("balanced, nonempty sequence lists required")
        self.sources=(light,ray)
        self.draws=0

    def __len__(self):
        return len(self.sources[0])

    def __getitem__(self,index):
        if not 0<=index<len(self):
            raise IndexError(index)
        row=self.sources[self.draws%2][index]
        self.draws+=1
        return row


def signatures(light,ray):
    for root in (light,ray):
        for split in ("train","dev"):
            if ids.read(root/split/"manifest.json")["split"]!=split:
                raise ValueError("split mismatch")
    old=learn32.data_id(ray)
    if ids.read(ids.ROOT/"evidence/training.json")["s32-391"]["data_id"]!=old:
        raise ValueError("expected ray2-1 training and development")
    return dict(light32=learn32.data_id(light),ray2=old,
                g32=ids.candidate("g32")[0]["sha256"],s32=ids.candidate("s32")[0]["sha256"],
                prior=ids.sha(Path(__file__).parent/"docs/karma-on-kayit.md"),
                script=ids.sha(__file__),opponent=ids.sha(opponent32.__file__),
                fit=ids.sha(fit2.__file__),load=ids.sha(learn32.__file__))


def trial(root,out,kind,training,dev,expected):
    folder=out/kind/"g32-391"
    result={}
    for n in (400,1200):
        opponent32.run(root,out/kind,"g32",391,training,dev,steps=1200,stop=n if n==400 else None)
        meta=ids.read(folder/"checkpoint.json")
        ck=learn32.verify_checkpoint(folder,meta["config"])
        if ck["step"]!=n or len(ck["sequence"])!=n or (kind=="mix" and training.draws!=n*4):
            raise ValueError("wrong training budget")
        net=spatial.Net(32)
        net.load_state_dict(ck["model"])
        net.eval()
        path=folder/f"step{n}.g2"
        spatial.export(net,path)
        if n==400:
            shutil.copyfile(folder/"last.pt",folder/"step400.pt")
        sha=ids.sha(path)
        if sha!=fit2.digest(net) or (n==400 and kind=="light" and sha!=expected):
            raise ValueError("400 step control or export mismatch")
        result[kind+str(n)]=dict(sha=sha,checkpoint=meta["sha"],initial=ck["config"]["initial"],
            light=n*(2 if kind=="mix" else 4),ray=n*(2 if kind=="mix" else 0),
            order=ids.digest("".join(ck["sequence"]).encode()),curve=ck["curve"])
        print(kind,n,sha,flush=True)
    return result


def train(light,ray,out):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    sources=signatures(light,ray)
    data,dev=(learn32.load_data(learn32.paths(light,k)) for k in ("train","dev"))
    old=fit2.dataset(ray,"train")
    if len(data)!=16 or len(old)!=16:
        raise ValueError("need both registered training sets")
    out.mkdir(parents=True,exist_ok=False)
    ids.atomic(out/"sources.json",sources)
    runs=trial(light,out,"light",data,dev,sources["g32"])
    runs.update(trial(light,out,"mix",Alternating(data,old),dev,sources["g32"]))
    if len({m["initial"] for m in runs.values()})!=1:
        raise ValueError("initial models differ")
    ids.atomic(out/"weights.json",runs)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("light",type=Path)
    ap.add_argument("ray",type=Path)
    ap.add_argument("out",type=Path)
    args=ap.parse_args()
    train(args.light,args.ray,args.out)
