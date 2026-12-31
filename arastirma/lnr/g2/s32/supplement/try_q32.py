"""Isolated launch of a rejected follow-up. Reuses immutable SDK inputs, no test data."""
import shutil,sys,subprocess as sp,os
from pathlib import Path
from identity import ROOT,HERE,WORK,EV,ORIGINAL,atomic,candidate,record,read,sha
import package32 as pkg
SOURCE='8937462b560611780ef4bc3ddc4915ceedb536c4'

def prepare():
    work=pkg.new('qlab')
    for name in set(pkg.FILES+['game/proof.py','models/fast.g2','s32/lnr.py','trials.py','evidence/exam-lock.json']):
        src=ROOT/name
        dst=work/name
        dst.parent.mkdir(exist_ok=True,parents=True)
        if src.is_symlink():raise ValueError('link')
        shutil.copyfile(src,dst)
    target=work/'s32/models'
    target.mkdir()
    q=HERE/'supplement/q32.g2'
    spec=record('q32',q,ORIGINAL,SOURCE)
    if spec['sha256']!=read(q.with_suffix('.json'))['sha256']:raise ValueError('pilot changed')
    spec.update(file='s32/models/q32.g2',control=candidate('g32')[0]['sha256'],recipe=sha(q.parent/'q32.py'))
    shutil.copyfile(q,target/'q32.g2')
    atomic(target/'catalog.json',dict(q32=spec))
    if not pkg.SDK.is_dir():raise ValueError('install primary game first')
    dst=work/'.work/s32/game'
    for key in ('cache','upstream','stock','tree.json'):
        p=pkg.SDK/key
        if p.is_dir():shutil.copytree(p,dst/key)
        else:shutil.copyfile(p,dst/key)
    return work

def test():
    with pkg.lock(True,'research'),pkg.lock(True):
        work=prepare()
        env=dict(os.environ,PYTHONPATH=os.pathsep.join([str(work/'s32'),str(work)]),TMPDIR=str(work/'.work'))
        sp.run([sys.executable,Path(__file__).resolve(),'--run'],env=env,cwd=work,check=True)
    return work
def play():
    import numpy as np
    from game import proof
    if ROOT!=Path.cwd() or not ROOT.name.startswith('qlab-'):raise ValueError('isolated job required')
    receipt=pkg.install('q32',True)
    sessions={}
    for level in ['easy','fence']:
        ref=pkg.play('q32',True,level)
        path=ROOT/ref['proof']
        out=read(path)
        rows=proof.rows(path.parent/'play')
        for sample in out['samples']:
            if not sample['active']:continue
            row=rows[rows['frame']==sample['frame']][0]
            x,y=[proof.load(path.parent/'play',row,k) for k in 'XY']
            control=Path(__file__).resolve().parents[1]/'models/g32.g2'
            if sha(control)!=receipt['spec']['candidate']['control']:raise ValueError('G32 changed')
            pred=sp.check_output([pkg.location('q32')/'cpu',control,'320','180'],input=proof.floats(x).tobytes())
            expected=proof.codes(np.frombuffer(pred,'<f4').reshape(x.shape))
            sample['different_G32']=int((y!=expected).any(-1).sum())
        sessions[level]=out
    removed=pkg.rollback('q32')
    atomic(ROOT/'pilot.json',dict(package=receipt,sessions=sessions,removed=removed,scope='development only'))
if __name__=='__main__':
    if '--run' in sys.argv:play()
    else:print(test().relative_to(ROOT))
