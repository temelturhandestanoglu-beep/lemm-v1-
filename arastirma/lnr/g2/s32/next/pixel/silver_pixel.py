"""Single-process offline bridge for paired, independently licensed R/R2 input only."""
import sys,json
from pathlib import Path
from unittest.mock import patch
import numpy as np
from pnet import HERE,ROOT,load,infer,r
from silver import paired,look,r1pair
import torch

REF=('r42','r50','r52')
original=look.summarize

def identity(path):
    path=Path(path)
    r1pair.need(path.is_file() and not path.is_symlink(),'model')
    look.check_pins()
    before=r1pair.sha(path)
    m=load(path)
    r1pair.need(m.version!=16 and before==r1pair.sha(path),'pixel identity')
    pins={p.relative_to(ROOT).as_posix():r1pair.sha(p) for p in (
        HERE/'pnet.py',HERE/'silver_pixel.py',HERE/'ON-KAYIT.md',ROOT/'spatial.py',
        *(paired.HERE/k for k in ('paired.py','look.py','r1pair.py')),
        *(HERE.parent/k for k in ('contextnet.py','radiance.py','projection.py','frame.py','photometry.py','ON-KAYIT.md')),
        *(HERE.parent/'models'/(k+'.lnr') for k in REF))}
    return dict(model=before,architecture=m.version,width=m.w,dependencies={**pins,**look.PINS},
                torch=str(torch.__version__),numpy=str(np.__version__),seed=2027,samples=4000,
                minimum_families=8,minimum_pixels=64)

def inference(model):
    torch.set_num_threads(1)
    m=load(model)
    def calculate(x):
        y=infer(m,x.copy())
        look.require(x.shape==y.shape and y.dtype==np.float32 and np.isfinite(y).all()
                     and y.min()>=0 and y.max()<=1,'invalid output')
        return y
    return {'Y':calculate,'S32':look.legacy(ROOT/'models/s32.g2'),'G32':look.legacy(ROOT/'s32/models/g32.g2'),
        **{k.upper():(lambda x,q=r.load(HERE.parent/'models'/(k+'.lnr')):r.infer(q,x.copy())) for k in REF}}

def summary(rows,eligible):
    out=original(rows,eligible)
    out['additional']={k.upper():{g:look.pairwise(rows,g,k.upper()) for g in (*look.GROUPS,'clean','defect')} for k in REF}
    return out

def cli(argv):
    with patch.object(paired,'identity',identity),patch.object(look,'inference',inference),patch.object(look,'summarize',summary):
        return paired.cli(argv)
if __name__=='__main__':print(json.dumps(cli(sys.argv[1:]),ensure_ascii=False,indent=2))
