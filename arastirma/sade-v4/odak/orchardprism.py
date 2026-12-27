"""Extend the fourteen Prism displays with Orchard. Verify every original field."""
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

if __name__=="__main__":
    sys.dont_write_bytecode = True
    for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[key] = "1"

D = Path(__file__).resolve().parent
A = SimpleNamespace(**runpy.run_path(str(D/"orchardlattice.py")))
H,B,P,bind,NEW,V,CODES = A.H,A.B,A.P,A.bind,A.NEW,A.V,A.CODES
REFERENCE = "224c368236e19969420cfdec1df4218b69c76a31c2b00589d3bd4bffa749f6c6"
OUT = D/"evidence/prism_orchard.json"
BACKGROUND,PAIR,POST,CROSS,UNLIT,CONTROL = P.BACKGROUND,P.PAIR,P.POST,P.CROSS,P.UNLIT,P.CONTROL
globals().update(vars(A.extend(B,REFERENCE,"orchardprism.py")))


if __name__=="__main__":
    H.main(run,OUT)
