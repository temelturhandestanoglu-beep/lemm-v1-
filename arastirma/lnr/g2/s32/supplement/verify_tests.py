"""Run every S32 test on an isolated display, including viewer and Windows logic checks."""
import os,sys,subprocess as sp
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
os.chdir(ROOT)
sys.path[:0]=[str(ROOT/'s32'),str(ROOT)]
import game_deps as g,package32 as pkg
from identity import HERE

def main():
    path=pkg.new('suite')
    with g.display(g.env(pkg.SDK,path/'server'),path/'xvfb',1440,960) as display:
        e=os.environ.copy()
        for k in ('XAUTHORITY','DISPLAY'):e[k]=display[k]
        e.update(LNR_VIEW_TEST='1',LNR_G2=str(ROOT),PYTHONPATH=os.pathsep.join([str(HERE),str(ROOT)]),
            OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
        for args in (('s32/lnr.py','test'),('s32/windows/test_port.py',),
                     ('s32/supplement/test_lifecycle32.py',),('s32/supplement/windows_long/test_uzun.py',)):
            sp.run([sys.executable,*args],env=e,check=True,timeout=240)
if __name__=='__main__':main()
