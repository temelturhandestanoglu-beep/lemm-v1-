"""From g2: python3 -B s32/next/pixel/lnr.py doctor | verify | test | continue [--one] | report."""
import argparse,sys,os,json,platform,subprocess,shutil
from pathlib import Path
base=Path(__file__).resolve().parent
sys.path[:0]=[str(base),str(base.parent),str(base.parents[1]),str(base.parents[2])]
for s in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']:os.environ[s]='1'
sys.dont_write_bytecode=True
def tests():
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONPATH=os.pathsep.join(sys.path[:4]))
    for name in ('tests','assess/tests','engine','screen','wide'):
        subprocess.run([sys.executable,'-B','-m','unittest','discover','-s',str(base/name)]+(['-t',str(base)] if name in ('engine','screen','wide') else []),env=env,check=True)
    return dict(tests='passed')
def doctor():
    import torch,numpy
    from pnet import WORK
    import silver_pixel
    root=base.parents[2]
    return dict(python=platform.python_version(),platform=platform.system(),arch=platform.machine(),
        torch=str(torch.__version__),cuda=torch.cuda.is_available(),numpy=numpy.__version__,
        tools={k:bool(shutil.which(k)) for k in ('git','cc','c++','Xvfb','pwsh','node')},
        train=dict(ray=(root/'.work/scene2/.work/train/manifest.json').exists(),
                   light=(root/'.work/s32-probe/light/data/train/manifest.json').exists()),
        cache=(WORK/'train.json').exists(),free_MiB=shutil.disk_usage(root).free//2**20,
        reference=silver_pixel.cli(['compare']),requires=['physical Windows x64 RX 9070 XT','licensed R/R2'])
def main():
    ap=argparse.ArgumentParser()
    cmds=ap.add_subparsers(dest='action',required=True)
    for s in ('doctor','verify','test','report'):cmds.add_parser(s)
    p=cmds.add_parser('continue')
    p.add_argument('--one',action='store_true')
    a=ap.parse_args()
    if a.action=='doctor':return doctor()
    if a.action=='test':return tests()
    if a.action=='continue':
        import research
        return research.advance(a.one)
    from integrity import verify
    verified=verify()
    if a.action=='verify':return verified
    import verdict_pixel
    return verdict_pixel.report()
if __name__=='__main__':print(json.dumps(main(),ensure_ascii=False,indent=2,allow_nan=False))
