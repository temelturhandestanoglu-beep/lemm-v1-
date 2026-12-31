"""Compute the same X=T geometry for multiple candidates using shared fixed input features."""
import argparse
import hashlib
from pathlib import Path

import numpy as np
import torch

import pnet
from benefit import base
from identity import sha
from . import identity_scene as probe
from . import quick


class Inputs:
    def __init__(self, models):
        self.models = models
        self.outputs = {name:{} for name in models}
        self.checked = set()

    @torch.no_grad()
    def apply(self, name, image):
        x = np.ascontiguousarray(image,dtype="f")
        key = (x.shape,hashlib.sha256(x.tobytes()).digest())
        if key not in self.outputs[name]:
            blocks = quick.extract(x)
            for k,net in self.models.items():
                delta = torch.cat([net.parts(f)["delta"] for f in blocks]).numpy()
                if k not in self.checked:
                    raw,pre = pnet.pre(net,x)
                    if not np.array_equal(raw,delta) or not np.array_equal(pre,x+delta):
                        raise ValueError("pre-clip response mismatch")
                    self.checked.add(k)
                self.outputs[k][key]=delta
        d = self.outputs[name][key]
        return d,x+d

    def release(self,name):
        del self.outputs[name]
        del self.models[name]


def run(paths):
    torch.set_num_threads(1)
    tags = {Path(path):sha(path) for path in paths}
    if not tags or len(tags)!=len(paths):
        raise ValueError("distinct models needed")
    models = {f:pnet.load(f) for f in tags}
    arrays = Inputs(models)
    g = probe.g
    for path,tag in tags.items():
        def fn(x):
            return arrays.apply(path,x)
        result = g.assess(fn)
        for mode,r in result["summary"].items():
            extra = probe.new_shapes(fn,mode)
            result["transfers"][mode]["new_shapes"]=extra
            r["checks"]["new_shapes"]=extra["passed"]
            r["pass"]=r["passed"]=r["passed"] and extra["passed"]
            print(path.parent.name,mode,r["checks"],flush=True)
        if path not in arrays.checked or sha(path)!=tag:
            raise ValueError("changed model")
        files=[__file__,probe.__file__,pnet.__file__,g.__file__,g.s.__file__,
               g.s.profile2.__file__,g.phase2.__file__,quick.__file__,probe.paired.__file__]
        result.update(model=tag,sha256=tag,synthetic=True,blind=False,regression_only=True,
                      version=models[path].version,kind="geometry",tools={
                         Path(p).parent.name+"/"+Path(p).name:sha(p) for p in files})
        result["pass"] = all(q["pass"] for q in result["summary"].values())
        arrays.release(path)
        yield path,result


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("runs",type=Path)
    cli.add_argument("folder",type=Path)
    cli.add_argument("jobs",nargs="+")
    args=cli.parse_args()
    for path,data in run([args.runs/k/"model.lnr" for k in args.jobs]):
        base.save(args.folder/(path.parent.name+"-geometry.json.gz"),data)
