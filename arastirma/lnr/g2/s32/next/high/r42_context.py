"""R42 source CPU vs center-only output. No screen access, game or SDK required."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np
import native
import radiance
from identity import sha
from temporal import frame_study
if __package__:
    from . import global_panel,verify_meter
else:
    import global_panel,verify_meter

EXPECTED="073bdf069e338602ce8484b0ce1a785618dfbeef95a72cad7fe28f8a59ab403e"


def exercise(root):
    model=radiance.HERE/"models/r42.lnr"
    if sha(model)!=EXPECTED or radiance.load(model).version!=14:
        raise ValueError("R42 expected")
    shutil.copyfile(model,root/"weights.lnr")
    for key,value in native.sources(model,"r42").items():
        file=root/key
        file.parent.mkdir(exist_ok=True)
        file.write_text(value)
    subprocess.run(["g++","-std=c++17","-O3","-ffp-contract=off",root/"runtime/cpu.cpp",
                   "-o",root/"cpu"],cwd=root,check=True)
    base=global_panel.compile_check(root)
    try:
        search=verify_meter.challenge(root)
    except ValueError as e:
        if str(e)!="No fractional mixture":
            raise
        search=dict(reason=str(e),ratio=None)
    cases=dict(frame_study.cases())
    stimuli={k:cases[k] for k in frame_study.COLORS}
    for i in range(17):
        stimuli["step"+str(i)]=cases["dark"]+(cases["warm"]-cases["dark"])*(i/16.)
    rows={}
    for label,x in stimuli.items():
        ratio,panel=global_panel.predict(root,x)
        full=global_panel.predict(root,x,True)
        if not np.array_equal(full,panel):
            raise ValueError("panel changed")
        y=frame_study.crop(full)
        tile=frame_study.crop(x,31)
        if not np.array_equal(tile,frame_study.crop(cases["dark"],31)):
            raise ValueError("tile changed")
        h,w=tile.shape[:2]
        raw=subprocess.check_output([root/"cpu",root/"weights.lnr",str(w),str(h)],input=tile.tobytes())
        crop=frame_study.crop(np.frombuffer(raw,"<f4").reshape(tile.shape))
        rows[label]=dict(ratio=ratio,bitwise_equal=True,full=hashlib.sha256(full.tobytes()).hexdigest(),
            tile=hashlib.sha256(tile.tobytes()).hexdigest(),crop_peak=float(abs(crop-y).max()),
            changed_pixels=int(np.any(crop!=y,axis=-1).sum()))
    return dict(scope="synthetic controls only",model=EXPECTED,
        sources={p.name:sha(p) for p in (Path(__file__),Path(frame_study.__file__),
                Path(global_panel.__file__),Path(verify_meter.__file__),root/"runtime/cpu.cpp")},
        meter=base,fractional=search,rows=rows)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("out",type=Path)
    args=ap.parse_args()
    if args.out.exists():
        ap.error("new output required")
    with tempfile.TemporaryDirectory(dir=args.out.resolve().parent) as t:
        data=exercise(Path(t))
    with args.out.open("x") as f:
        json.dump(data,f,allow_nan=False,separators=(",",":"))
