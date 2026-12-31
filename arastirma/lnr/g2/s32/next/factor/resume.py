"""Continue a locally interrupted R49–R52 recipe, leaving archived jobs alone."""
from pathlib import Path
import re,json,contextlib,io
import torch
from train import recover
from vault import sha,read,require,HERE,WORK

JOBS=('r49','r50','r51','r52')

def inspect(work,name):
    require(name in JOBS,'unknown continuation')
    root=work/'factor'/name
    pin=read('evidence/'+name+'.json')
    path=HERE/'models'/(name+'.lnr')
    digest=sha(path)
    require(pin['sha256']==digest,'weight identity')
    cfg=pin['config']
    script='margin.py' if name in JOBS[:2] else 'tutor.py'
    parent='r42' if name in JOBS[:2] else 'r49'
    require(cfg['source']==sha(HERE/script) and cfg['parent']==sha(HERE/'models'/(parent+'.lnr')),'lineage')
    if not root.exists() or not any(root.iterdir()):return 'archived'
    require(root.is_dir() and not root.is_symlink(),'checkpoint directory')
    info=root/'resume.json'
    require(info.is_file() and not info.is_symlink(),'checkpoint missing')
    meta=json.loads(info.read_text())
    token=meta['digest']
    require(isinstance(token,str) and re.fullmatch(r'[0-9a-f]{64}',token) and
            not (root/(token+'.pt')).is_symlink(),'checkpoint name')
    step=meta['step']
    require(type(step) is int and step in (400,800,1200),'step')
    require(sha(root/(token+'.pt'))==token,'checkpoint hash')
    model,result=root/'model.lnr',root/'result.json'
    if model.exists():require(sha(model)==digest and step==cfg['steps'],'output mismatch')
    if result.exists():
        require(model.is_file() and json.loads(result.read_text())==pin,'result mismatch')
        return 'completed'
    recover(root,cfg)
    return 'interrupted'

def advance(work=WORK,one=False):
    import radiance as r
    state={key:inspect(work,key) for key in JOBS}
    done=[]
    for key in JOBS:
        if state[key]!='interrupted':continue
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        import margin,tutor
        recipe=margin if key in JOBS[:2] else tutor
        samples=(margin.datasets(),) if recipe is margin else tutor.prepare()
        prior=r.WORK
        try:
            r.WORK=work
            with contextlib.redirect_stdout(io.StringIO()):
                recipe.fit(*samples,key)
        finally:r.WORK=prior
        state[key]=inspect(work,key)
        require(state[key]=='completed','incomplete restore')
        done.append(key)
        if one:break
    return dict(restored=done,states=state)
