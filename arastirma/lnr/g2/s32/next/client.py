"""Offline standalone build. No modifications to upstream, user profiles or G32."""
from pathlib import Path
import subprocess as sp,tempfile,shutil,os,sys,json,fcntl,contextlib
import numpy as np
import game_deps as g,trials,package32
from game.instrument import wire
from game import proof
from identity import atomic,sha,digest,encode,read
from radiance import HERE,WORK,ROOT,load
from native import sources

SDK=WORK/'game'
FILES=['neverball','weights.lnr','cpu']
def manifest(p):
    return {k:sha(p/k) for k in FILES}

@contextlib.contextmanager
def exclusive(timeout=0):
    import time
    g.private(WORK).mkdir(parents=True,exist_ok=True)
    with open(WORK/'busy.lock','a') as f:
        deadline=time.monotonic()+timeout
        while True:
            try:
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic()>=deadline:raise
                time.sleep(.5)
        yield

def integrity(model):
    m=load(model)
    h=sha(model)
    out=g.private(WORK/('bin-'+h+'-'+sha(HERE/'native.py')[:10]))
    src=sources(model,model.stem)
    spec=dict(sha256=h,version=m.version,width=m.w,params=sum(t.numel() for t in m.parameters()),
              rev=g.REV,name=model.stem,source={k:digest(v.encode()) for k,v in src.items()})
    return out,spec,src

def audit(model):
    out,spec,_=integrity(model)
    if set(p.name for p in out.iterdir())!=set(FILES+['receipt.json']):raise ValueError('foreign contents')
    for p in out.iterdir():
        if p.is_symlink() or not p.is_file() or p.stat().st_nlink!=1 or p.stat().st_uid!=os.getuid():
            raise ValueError('file ownership')
    receipt=read(out/'receipt.json')
    files=manifest(out)
    if (receipt['inode']!=out.stat().st_ino or receipt['spec']!=spec or receipt['files']!=files or
        spec['sha256']!=files['weights.lnr'] or receipt['package']!=digest(encode([spec,files]))):
        raise ValueError('installed model or build changed')
    return out,receipt

def rollback(model):
    p,r=audit(model)
    for k in FILES+['receipt.json']:(p/k).unlink()
    p.rmdir()
    return dict(removed=r['package'])

def install(model,offline=True):
    out,spec,src=integrity(model)
    if out.exists():return audit(model)
    g.ensure(SDK,offline)
    with tempfile.TemporaryDirectory(dir=WORK) as td:
        t=Path(td)
        for k,v in src.items():
            (t/k).parent.mkdir(exist_ok=True)
            (t/k).write_text(v)
        tree=t/'client'
        shutil.copytree(SDK/'upstream',tree)
        wire(tree)
        env=g.env(SDK,t/'compiler')
        dest=t/'out'
        dest.mkdir()
        c=['g++','-std=c++17','-pthread','-Wall','-O3']
        sp.run(c+['-ffp-contract=off',t/'runtime/cpu.cpp','-o',dest/'cpu'],env=env,check=True)
        sp.run(c+['-c',t/'game/bridge.cpp','-o',tree/'lnr.o'],env=env,check=True)
        b=g.build(SDK,tree,'lnr.o -pthread -lstdc++ -l:libX11.so.6')
        shutil.copy2(b,dest/'neverball')
        shutil.copyfile(model,dest/'weights.lnr')
        files=manifest(dest)
        if files['weights.lnr']!=spec['sha256']:raise ValueError('race')
        atomic(dest/'receipt.json',dict(spec=spec,inode=dest.stat().st_ino,files=files,package=digest(encode([spec,files]))))
        dest.rename(out)
    return audit(model)

def run(model,level='easy',route=3,size=(320,180),seconds=8,minimum=72,work=None):
    home,rec=audit(model)
    if work is None:work=Path(tempfile.mkdtemp(dir=WORK,prefix='play-'))
    else:work=g.private(work)
    print(work,flush=True)
    folder=work/'run'
    binary=home/'neverball'
    weights=home/'weights.lnr'
    args=dict(level='map-easy/'+level,sdk=SDK)
    if route==0:return trials.run(binary,weights,folder,0,size,**args)
    with g.display(g.env(SDK,work/'server'),work/'xvfb',max(800,size[0]),max(600,size[1])) as screen:
        result=trials.run(binary,weights,folder,route,size,seconds,minimum,private_display=screen,**args)
    h=rec['spec']['sha256']
    log=(folder/'run.log').read_text(errors='replace')
    if result['run']['binary']!=rec['files']['neverball'] or result['run']['model']!=h or (
        ('LNR loaded '+h+' '+model.stem+' ') not in log or ('LNR evaluated '+h+' ') not in log):
        raise ValueError('model chain')
    if route==3:
        result.update(proof.confirm(folder,weights,home/'cpu',False))
        for s in result['samples']:
            row=dict(frame=s['frame'],w=size[0],h=size[1])
            x,y,z,p=[proof.load(folder,row,k) for k in 'XYZP']
            w,l=size
            visible=(z==p).all(-1)&(y==z).all(-1)&(x!=y).any(-1)
            s['center']=int(visible[l//4:3*l//4,w//4:3*w//4].sum())
        try:
            package32.check_presentation(result,h)
        except ValueError:
            atomic(WORK/(work.name+'-rejected.json'),dict(result,package=rec['package']))
            raise
        if any(s['center']<64 for s in result['samples'] if s['active']):raise ValueError('center')
    result.update(package=rec['package'],evaluated=h)
    atomic(work/'result.json',result)
    return result

if __name__=='__main__':
    p=Path(sys.argv[1]).resolve()
    with exclusive():
        print(install(p)[1]['package'],flush=True)
        if len(sys.argv)>2:
            print(run(p,sys.argv[2])['all_play'])
