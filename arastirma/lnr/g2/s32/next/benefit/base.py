"""Byte-checked reusable controls. Only the two previously opened regression sets."""
from pathlib import Path
import gzip,json,io
import numpy as np
import torch
import fit2,identity,light32,phase2,regression32,scene2,spatial
from identity import sha,digest,read,encode
from . import measure as m

RAY=identity.ROOT/".work/scene2/.work"
LIGHT=identity.ROOT/".work/s32/blind/exam"
CACHE=identity.ROOT/".work/lumen/benefit/cache"
DOMAINS=("ray2","light32")


def net(name):
    record,path=identity.candidate(name)
    v=spatial.decode(path.read_bytes())
    return lambda x:spatial.predict(v,x)


def legacy(domain):
    if domain=="ray2":
        root=RAY/"exam"
        files=regression32.legacy(root)
    elif domain=="light32":
        root=LIGHT
        if read(root/"manifest.json")!=read(identity.EV/"exam.json"):
            raise ValueError("not the previously opened Light32 data")
        files=light32.verify("exam",root)
    else:
        raise ValueError("unsupported domain")
    specs=read(root/"manifest.json")["scenes"]
    if len(files)!=8 or len({s["family"] for s in specs})!=8:
        raise ValueError("incomplete regression")
    return files,max(s["repeat_max"] for s in specs)


def channels():
    return {"X":0.,"alpha05":.05,"alpha25":.25,"alpha50":.5,"alpha75":.75,"S32":1.}


def mix(x,y,a,mode):
    return m.code(x+a*(y-x) if 0<a<1 else y if a==1 else x,mode)


def model_id():
    return dict(s32=identity.candidate("s32")[0]["sha256"],g32=identity.candidate("g32")[0]["sha256"],
                measure=sha(m.__file__),g2=sha(m.m.__file__),engine=sha(spatial.__file__),
                source=sha(__file__),encoder=sha(identity.ROOT/"game/proof.py"))


def load(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def save(path,data):
    b=gzip.compress(encode(data),mtime=0)
    if path.exists():
        if path.read_bytes()!=b:
            raise ValueError("refusing to replace prior results")
        return
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp=path.with_suffix(".tmp")
    tmp.write_bytes(b)
    tmp.replace(path)


def one(path,mode,domain,s,g,source):
    cfg=dict(source=source,scene=sha(path),domain=domain,mode=mode)
    folder=CACHE/digest(encode(cfg))
    rec=folder/"rows.json.gz"
    data=folder/"s.npz"
    if rec.exists():
        old=load(rec)
        if old["config"]!=cfg or old["sha"]!=sha(data):
            raise ValueError("corrupt control cache")
        return old["rows"],data
    scene=m.Scene(fit2.npz(path),mode)
    sy,sy0=s(scene.x),s(scene.x0)
    rows={key:scene.score(mix(scene.x,sy,a,mode),mix(scene.x0,sy0,a,mode))
          for key,a in channels().items()}
    rows["G32"]=scene.score(m.code(g(scene.x),mode),m.code(g(scene.x0),mode))
    folder.mkdir(exist_ok=True,parents=True)
    tmp=folder/"tmp.npz"
    np.savez_compressed(tmp,y=sy,y0=sy0)
    tmp.replace(data)
    save(rec,dict(config=cfg,sha=sha(data),rows=rows))
    return rows,data


def prepare():
    torch.set_num_threads(1)
    source=model_id()
    s,g=net("s32"),net("g32")
    result={}
    for domain in DOMAINS:
        paths,noise=legacy(domain)
        for mode in m.MODES:
            control,files={},{}
            for path in paths:
                row,data=one(path,mode,domain,s,g,source)
                control[path.stem]=row
                files[path.stem]=(path,data)
            frozen=m.classify(control,noise)
            print(domain,mode,"B",frozen["all"]["B"],flush=True)
            result[domain+"_"+mode]=dict(noise=noise,rows=control,frozen=frozen,files=files)
    return result


if __name__=="__main__":
    prepare()
