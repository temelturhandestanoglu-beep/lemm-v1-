"""End-to-end failure controls and a completely separate uninstrumented stock check."""
import subprocess as sp,time,shutil,struct
import numpy as np
import game_deps as g
from game.proof import rows,load
from identity import ROOT,atomic,candidate
import package32 as pkg
import trials

def negative(name):
    pack=pkg.location(name)
    source=candidate(name)[1].read_bytes()
    def edit(i):
        b=bytearray(source)
        b[i]^=1
        return b
    zero=bytes(len(source)-20)
    check=2166136261
    for b in zero:check=((check^b)*16777619)&0xffffffff
    variants={'missing':None,'truncated':source[:-4],'version':edit(4),'width':edit(8),
              'modified':edit(-1),'wrong-valid-F':(ROOT/'models/fast.g2').read_bytes(),
              'wrong-valid-spatial':(ROOT/'models/s16.g2').read_bytes(),
              'zero':source[:16]+struct.pack('<I',check)+zero}
    root=pkg.new('controls')
    results={}
    with pkg.lock(False),g.display(g.env(pkg.SDK,root/'server'),root/'xvfb',800,600) as display:
        receipt=pkg.audit(name)
        for mode,raw in variants.items():
            path=root/(mode+'.g2')
            if raw is not None:path.write_bytes(raw)
            folder=root/mode
            status=trials.run(pack/'neverball-s32',path,folder,3,(321,181),1,72,
                              sdk=pkg.SDK,private_display=display)
            reason=next((s for s in (folder/'run.log').read_text().splitlines() if s.startswith('G2 error')),None)
            captures=[r for r in rows(folder) if (folder/(str(int(r['frame']))+'X.rgba')).exists()]
            if status['counts']['on'] or status['counts']['missed'] or status['errors']!=1 or not reason or len(captures)<63:
                raise ValueError(mode)
            for row in captures:
                x,y,z,p=[load(folder,row,k) for k in 'XYZP']
                if not np.array_equal(x,y) or not np.array_equal(z,p):raise ValueError('changed fallback')
            if mode=='zero':
                x=np.frombuffer(np.random.default_rng(391).random((181,321,3),dtype='f').tobytes(),'<f')
                y=sp.check_output([pack/'cpu',path,'321','181'],input=x.tobytes())
                if x.tobytes()!=y:raise ValueError('nonidentity zero model')
            results[mode]=dict(input=status['run']['model'],reason=reason,frames=len(captures),applied=0,screen_max=0,off_max=0)
    report=dict(package=receipt['package'],model=receipt['spec']['candidate']['sha256'],cases=results,
                independent_zero_identity=True)
    atomic(root/'report.json',report)
    return report

def stock(name):
    with pkg.lock(False):
        if pkg.location(name).exists():raise ValueError('rollback first')
        binary=pkg.SDK/'stock/neverball'
        home=pkg.new('stock')
        e=g.env(pkg.SDK,home/'profile')
        cfg=home/'profile/.neverball'
        cfg.mkdir()
        (cfg/'neverballrc').write_text('width 320\nheight 180\nvsync 0\nonline 0\nmusic_volume 0\nsound_volume 0\n')
        with g.display(e,home/'xvfb',800,600) as env,(home/'output.log').open('xb') as f:
            p=sp.Popen([binary,'-d',pkg.SDK/'stock/data','-l','map-easy/easy.sol'],env=env,cwd=home,stdout=f,stderr=f)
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
                frames=[pkg.sha(p) for p in sorted((cfg/'Screenshots').glob('*.png'))]
                if len(set(frames))!=2 or 'LNR' in title or b'nr_scene' in sp.check_output(['nm',binary]):
                    raise ValueError('stock check')
                return dict(title=title,frames=frames,sha=pkg.sha(binary),removed=name,stock=True)
            finally:
                if p.poll() is None:p.terminate()
                p.wait(timeout=15)
