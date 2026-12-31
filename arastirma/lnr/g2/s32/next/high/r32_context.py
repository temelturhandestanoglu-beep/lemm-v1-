"""Additional synthetic controls using the published full-frame vs tile inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

import numpy as np
from high import global_panel
from temporal import frame_study as experiment
import native
import radiance as r
from identity import sha


def check(pack):
    model=r.HERE/"models/r32.lnr"
    expected="17cc9d6403b074038a033d3ef31c1ec14463b03c3e38dff28eea243ed02cc063"
    receipt=json.loads((pack/"receipt.json").read_bytes())
    if sha(model)!=expected or receipt["spec"]["sha256"]!=expected:
        raise ValueError("R32 expected")
    for filename,pin in receipt["files"].items():
        if sha(pack/filename)!=pin:
            raise ValueError("package changed")
    with tempfile.TemporaryDirectory(dir=r.WORK) as root:
        tmp=Path(root)
        for k in ("weights.lnr","cpu"):
            shutil.copy(pack/k,tmp/k)
        for key,value in native.sources(tmp/"weights.lnr","r32").items():
            if hashlib.sha256(value.encode()).hexdigest()!=receipt["spec"]["source"][key]:
                raise ValueError("source")
            p=tmp/key
            p.parent.mkdir(exist_ok=True)
            p.write_text(value)
        baseline=global_panel.compile_check(tmp)
        rows={}
        cases=dict(experiment.cases())
        # Compare every registered outer color, then interpolate only the exterior
        # from gray to warm in a fixed 17-point sweep. Keep all results.
        colors={k:cases[k] for k in experiment.COLORS}
        for i in range(17):
            image=cases["dark"]+(cases["warm"]-cases["dark"])*(i/16.)
            if not np.array_equal(experiment.crop(image,31),experiment.crop(cases["warm"],31)):
                raise ValueError("tile changed")
            colors["step"+str(i)]=image
        for label,x in colors.items():
            ratio,panel=global_panel.predict(tmp,x)
            full=global_panel.predict(tmp,x,True)
            if not np.array_equal(full,panel):
                raise ValueError("panel changed")
            y=experiment.crop(full)
            tile=experiment.crop(x,31)
            h,w=tile.shape[:2]
            import subprocess
            raw=subprocess.check_output([tmp/"cpu",tmp/"weights.lnr",str(w),str(h)],input=tile.tobytes())
            crop=experiment.crop(np.frombuffer(raw,"<f4").reshape(tile.shape))
            rows[label]=dict(ratio=ratio,bitwise_equal=True,full=hashlib.sha256(full.tobytes()).hexdigest(),
               tile=hashlib.sha256(tile.tobytes()).hexdigest(),crop_peak=float(abs(crop-y).max()),
               changed_pixels=int(np.any(crop!=y,axis=-1).sum()))
    return dict(scope="additional synthetic control only",model=expected,
         helper=sha(global_panel.__file__),protocol=sha(experiment.__file__),source=sha(__file__),
         meter=baseline,rows=rows)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("pack",type=Path)
    ap.add_argument("out",type=Path)
    args=ap.parse_args()
    result=check(args.pack)
    with args.out.open("x") as f:
        json.dump(result,f,allow_nan=False,separators=(",",":"))
    print([(key,row["ratio"],row["crop_peak"]) for key,row in result["rows"].items()])
