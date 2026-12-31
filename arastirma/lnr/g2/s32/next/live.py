"""Private Linux game diagnostics. Keep pixel data in short-lived .work folders only."""
from pathlib import Path
import tempfile,time,subprocess as sp,struct,sys,json
import numpy as np
import client as c,game_deps as g,radiance as r,trials
from game.proof import rows,codes,floats,load,sha
from audit.windows_audit import Period
from audit.verify_frames import sample_indices,parity
from train import record

def active(a):
    segments=[]
    prev=None
    for row in a:
        if not (row['on']==row['applied']==row['play']==1):
            prev=None
            continue
        if prev is None or row['tick']<prev['tick'] or row['ms']>1000:
            p=Period()
            segments.append(p)
        else:
            p.add(int(row['frame']),round(row['ms']*1e6),int(row['tick']-prev['tick']))
        prev=row
    return [p.result(len(a)) for p in segments]

def inspect(home,folder,info):
    a=rows(folder)
    play=a[a['play']==1]
    picks=sample_indices([dict(zip(play.dtype.names,u)) for u in play])
    chosen=[]
    for i in sorted(picks):
        row=play[i-1]
        w,h,f=[int(row[k]) for k in ('w','h','frame')]
        raw=[(folder/f'{f}{k}.rgba').read_bytes() for k in 'XYZP']
        xy=parity(*raw[:2])
        zp=parity(*raw[2:])
        on=bool(row['applied'])
        if not xy['alpha'] or (not on and not xy['raw']) or not zp['rgb']:
            raise ValueError(('channels',i,xy,zp))
        x,y,z,p=[load(folder,row,k) for k in 'XYZP']
        cpu=np.frombuffer(sp.check_output([home/'cpu',home/'weights.lnr',str(w),str(h)],
                 input=floats(x).tobytes()),'<f4').reshape(x.shape)
        err=int(abs((codes(cpu) if on else x).astype(int)-y).max())
        roi=((x!=y).any(-1)&(y==z).all(-1)&(z==p).all(-1))[h//4:3*h//4,w//4:3*w//4]
        if err>1 or (on and roi.sum()<64):raise ValueError(('CPU or ROI',i,err,roi.sum()))
        chosen.append(dict(ordinal=i,frame=f,on=on,tick=int(row['tick']),error=err,center=int(roi.sum()),
           xy=xy,zp=zp,rgba=[sha(v) for v in raw]))
    info.update(selected=chosen,active=active(a),presentation='Xvfb XGetImage RGB, P alpha synthesized',
                trace=[list(map(int,[u['frame'],u['tick'],u['play'],u['on'],u['applied'],u['inputs'],round(u['ms']*1e6)])) for u in a])
    return info

def negative(model):
    home,rec=c.audit(model)
    src=model.read_bytes()
    def flip(i):
        b=bytearray(src)
        b[i]^=1
        return b
    zero=bytes(len(src)-48)
    variants=dict(missing=None,truncated=src[:-4],format=flip(4),width=flip(8),changed=flip(-1),
                  wrong=(r.HERE/'models/r15.lnr').read_bytes(),
                  other=(r.HERE/'models/c7.lnr').read_bytes(),
                  zero=src[:16]+struct.pack('<I',r.checksum(zero))+src[20:48]+zero)
    results={}
    with tempfile.TemporaryDirectory(dir=c.WORK) as d:
        root=Path(d)
        with g.display(g.env(c.SDK,root/'server'),root/'xvfb',800,600) as display:
            for name,raw in variants.items():
                with tempfile.TemporaryDirectory(dir=root) as t:
                    folder=Path(t)/'run'
                    path=Path(t)/'altered.lnr'
                    if raw is not None:path.write_bytes(raw)
                    q=trials.run(home/'neverball',path,folder,3,(321,181),1,72,sdk=c.SDK,private_display=display)
                    reason=next((s for s in (folder/'run.log').read_text().splitlines() if s.startswith('G2 error')),None)
                    captured=[u for u in rows(folder) if (folder/f"{int(u['frame'])}X.rgba").exists()]
                    if q['errors']!=1 or q['counts']['on'] or q['counts']['missed'] or not reason or len(captured)<63:
                        raise ValueError((name,reason))
                    for u in captured:
                        x,y,z,p=[(folder/f"{int(u['frame'])}{k}.rgba").read_bytes() for k in 'XYZP']
                        if x!=y or not parity(z,p)['rgb']:raise ValueError('unsafe fallback')
                    if name=='zero':
                        x=np.random.default_rng(391).random((181,321,3),dtype='f').tobytes()
                        if x!=sp.check_output([home/'cpu',path,'321','181'],input=x):raise ValueError('zero')
                    results[name]=dict(reason=reason,model=q['run']['model'],off=len(captured))
    return results

# Isolated stock launch, based on the immutable controls32.stock check.
def stock(model):
    name=model.stem
    if c.integrity(model)[0].exists():raise ValueError('rollback first')
    with tempfile.TemporaryDirectory(dir=c.WORK) as temp:
        binary=c.SDK/'stock/neverball'
        home=Path(temp)
        e=g.env(c.SDK,home/'profile')
        cfg=home/'profile/.neverball'
        cfg.mkdir()
        (cfg/'neverballrc').write_text('width 320\nheight 180\nvsync 0\nonline 0\nmusic_volume 0\nsound_volume 0\n')
        with g.display(e,home/'xvfb',800,600) as env,(home/'output.log').open('xb') as f:
            p=sp.Popen([binary,'-d',c.SDK/'stock/data','-l','map-easy/easy.sol'],env=env,cwd=home,stdout=f,stderr=f)
            def xdo(*args):
                return sp.check_output(['xdotool',*args],env=env,timeout=30,text=True).strip()
            try:
                win=xdo('search','--sync','--onlyvisible','--name','Neverball').splitlines()[0]
                xdo('windowfocus',win)
                time.sleep(2)
                xdo('key','Return')
                time.sleep(3)
                xdo('key','F12')
                xdo('keydown','Up')
                time.sleep(.5)
                xdo('keyup','Up')
                xdo('keydown','d')
                time.sleep(.8)
                xdo('keyup','d')
                xdo('key','F12')
                time.sleep(1)
                title=xdo('getwindowname',win)
                frames=[c.sha(p) for p in sorted((cfg/'Screenshots').glob('*.png'))]
                if len(set(frames))!=2 or 'LNR' in title or b'nr_scene' in sp.check_output(['nm',binary]):
                    raise ValueError('stock check')
                return dict(title=title,frames=frames,sha=c.sha(binary),removed=name,stock=True)
            finally:
                if p.poll() is None:p.terminate()
                p.wait(timeout=15)

def cycle(model,out,mode='all'):
    if out.exists():raise FileExistsError(out)
    with c.exclusive(timeout=180):
        fresh=not c.integrity(model)[0].exists()
        home,rec=c.install(model)
        data=dict(model=c.sha(model),package=rec['package'],binary=rec['files']['neverball'])
        if mode=='negative':
            data['negative']=negative(model)
        elif mode in ('all','play'):
            if mode=='all' and fresh:data['start']=dict(absent=True)
            if mode=='all' and not fresh:
                data['start']=c.rollback(model)
                home,rec=c.install(model)
                data.update(package=rec['package'],binary=rec['files']['neverball'])
            for level in (['easy','fence','easy'] if mode=='all' else ['easy']):
                with tempfile.TemporaryDirectory(dir=c.WORK) as temp:
                    info=c.run(model,level,seconds=1,minimum=240,work=Path(temp))
                    data.setdefault('play',[]).append(inspect(home,Path(temp)/'run',info))
                    print('verified',level,max(v['credited_s'] for v in info['active']),flush=True)
            if mode=='all':
                data['removed']=c.rollback(model)
                data['stock']=stock(model)
                data['reinstall']=c.install(model)[1]['package']
                data['rechecked']=c.audit(model)[1]['package']
        else:raise ValueError(mode)
        record(out,data)
if __name__=='__main__':cycle(Path(sys.argv[1]).resolve(),Path(sys.argv[2]),sys.argv[3])
