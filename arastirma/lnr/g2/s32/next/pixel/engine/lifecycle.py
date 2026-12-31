"""Research installation lifecycle. Private inputs only, no automatic desktop activity."""
from pathlib import Path
import os,subprocess as sp,tempfile,time,struct
import numpy as np
from . import runner as e,diagnose
from audit.verify_frames import parity
import client,trials

def zero_bytes(src):
    from pnet import checksum
    zero=bytes(len(src)-48)
    return src[:16]+struct.pack('<I',checksum(zero))+src[20:48]+zero

def negative(home,other):
    with client.exclusive(timeout=600),e.lock(True),tempfile.TemporaryDirectory(dir=e.WORK) as temp:
        root=Path(temp)
        rec=e.verify(home)
        src=(home/'weights.lnr').read_bytes()
        if src==other.read_bytes():raise ValueError('negative source cannot match')
        def flip(i):
            b=bytearray(src);b[i]^=1;return b
        variants=dict(missing=None,truncated=src[:-4],format=flip(4),width=flip(8),damaged=flip(-1),
                      valid_other=other.read_bytes(),zero=zero_bytes(src))
        results={}
        with e.g.display(e.g.env(e.SDK,root/'server'),root/'xvfb',800,600) as display:
            display['LP_NUM_THREADS']='1'
            for name,raw in variants.items():
                with tempfile.TemporaryDirectory(dir=root) as inner:
                    folder=Path(inner)/'run'
                    path=Path(inner)/'altered.lnr'
                    if raw is not None:path.write_bytes(raw)
                    q=trials.run(home/'neverball',path,folder,3,(321,181),0,72,sdk=e.SDK,private_display=display)
                    reason=next((s for s in (folder/'run.log').read_text().splitlines() if s.startswith('G2 error')),None)
                    rows=diagnose.proof.rows(folder)
                    captured=[int(u['frame'])for u in rows if (folder/f"{int(u['frame'])}X.rgba").exists()]
                    if q['errors']!=1 or q['counts']['on'] or q['counts']['missed'] or not reason or len(captured)<9:
                        raise ValueError((name,reason,len(captured)))
                    for i in captured:
                        x,y,z,p=[(folder/f"{i}{k}.rgba").read_bytes() for k in 'XYZP']
                        if x!=y or not parity(z,p)['rgb']:raise ValueError('unsafe fallback')
                    if name=='zero':
                        x=np.random.default_rng(391).random((181,321,3),dtype='f').tobytes()
                        if x!=sp.check_output([home/'cpu',path,'321','181'],input=x):raise ValueError('zero')
                    results[name]=dict(reason=reason,model=q['run']['model'],off=captured,unchanged=True,zp_rgb=True)
        return dict(package=rec['package'],cases=results)

def stock(removed):
    if removed.exists():raise ValueError('rollback first')
    with client.exclusive(timeout=600),tempfile.TemporaryDirectory(dir=e.WORK) as temp:
        binary=e.SDK/'stock/neverball'
        root=Path(temp)
        local=e.g.env(e.SDK,root/'profile')
        local.update(LP_NUM_THREADS='1')
        cfg=root/'profile/.neverball'
        cfg.mkdir()
        (cfg/'neverballrc').write_text('width 320\nheight 180\nvsync 0\nonline 0\nmusic_volume 0\nsound_volume 0\n')
        with e.g.display(local,root/'xvfb',800,600) as env,(root/'output.log').open('xb') as f:
            p=sp.Popen([binary,'-d',e.SDK/'stock/data','-l','map-easy/easy.sol'],env=env,cwd=root,stdout=f,stderr=f)
            def xdo(*args):
                return sp.check_output(['xdotool',*args],env=env,timeout=30,text=True).strip()
            try:
                win=xdo('search','--sync','--onlyvisible','--name','Neverball').splitlines()[0]
                xdo('windowfocus',win)
                time.sleep(2);xdo('key','Return');time.sleep(3);xdo('key','F12')
                xdo('keydown','Up');time.sleep(.5);xdo('keyup','Up')
                xdo('keydown','d');time.sleep(.8);xdo('keyup','d');xdo('key','F12');time.sleep(1)
                title=xdo('getwindowname',win)
                frames=[e.sha(q) for q in sorted((cfg/'Screenshots').glob('*.png'))]
                if len(set(frames))!=2 or 'LNR' in title or b'nr_scene' in sp.check_output(['nm',binary]):
                    raise ValueError('stock check')
                return dict(title=title,frames=frames,sha=e.sha(binary),stock=True)
            finally:
                if p.poll() is None:p.terminate()
                p.wait(timeout=15)

def cycle(model,label,output):
    model,output=Path(model),Path(output)
    output.mkdir(exist_ok=False)
    home=e.install(model,label)
    manifest=e.verify(home)
    def save(k,v):
        with (output/(k+'.json')).open('xb')as f:f.write(e.encode(v))
        print(k,v.get('passed'),flush=True)
    with e.lock(True):
        try:e.rollback(home)
        except BlockingIOError:pass
        else:raise ValueError('install lock')
    for i,level in enumerate(('easy','fence','easy','maze')):
        save(f'{i}-{level}',diagnose.run(home,level))
    after_play(model,label,output,home,manifest)

def after_play(model,label,output,home,manifest):
    if manifest!=e.verify(home):raise ValueError('changed installation')
    def save(k,v):
        with (output/(k+'.json')).open('xb')as f:f.write(e.encode(v))
        print(k,v.get('passed'),flush=True)
    other=e.ROOT/'s32/next/pixel/models/p01.lnr'
    save('negative',negative(home,other))
    raw=model.read_bytes()
    with tempfile.TemporaryDirectory(dir=e.WORK) as temp:
        p=Path(temp)/'sıfır özel.lnr';p.write_bytes(zero_bytes(raw))
        zero=e.install(p,label+'-zero')
        save('zero',diagnose.run(zero,zero=True))
        e.rollback(zero)
    before=e.rollback(home)
    save('stock',stock(home))
    second=e.install(model,label)
    after=e.verify(second)
    save('reinstall',dict(blocked_while_locked=True,package=before,reinstalled=after['package'],
         same_files=manifest['files']==after['files'],same_source=manifest['spec']==after['spec'],
         cache=after['cache'],offline=True))
    save('restart',diagnose.run(second))

if __name__=='__main__':
    import sys
    cycle(*sys.argv[1:])
