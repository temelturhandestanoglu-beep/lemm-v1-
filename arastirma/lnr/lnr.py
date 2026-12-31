"""LNR command-line entry point. All products remain under .work."""
import os
import sys
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
os.environ.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1")
sys.dont_write_bytecode=True
from tools.common import ROOT, WORK, safe, doctor, run

if __name__=="__main__":
    safe(WORK).mkdir(exist_ok=True)
    os.environ["TMPDIR"]=str(WORK)
    if sys.argv[1:]==["pilot"]:
        from tools.pilot import pilot
        pilot()
    elif sys.argv[1:]==["doctor"]:
        with run("doctor",{}) as (_,m):
            m["machine"]=doctor()
            print(m["machine"])
    else:
        raise SystemExit("lnr.py pilot | doctor")
