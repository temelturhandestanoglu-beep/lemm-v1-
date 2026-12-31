"""Sample a real full-size viewport after entry at 320x180. Not a timing run."""
from concurrent.futures import ThreadPoolExecutor
import os,subprocess as sp,time
import numpy as np
from game import proof
import trials,game_deps as g,package32 as p
from identity import WORK,ROOT,sha,atomic

def drive(home,display,w,h,worker,pause):
    def xdo(*args):
        return sp.check_output(['xdotool',*args],env=display,text=True,timeout=90).strip()
    win=xdo('search','--sync','--onlyvisible','--name','Neverball').splitlines()[-1]
    xdo('windowfocus','--sync',win)
    start=time.monotonic()
    while ' ON ' not in xdo('getwindowname',win):
        if worker.done() or time.monotonic()-start>110:raise ValueError('no ON')
        time.sleep(.03)
    xdo('windowmove','--sync',win,'24','24')
    geo=xdo('getwindowgeometry','--shell',win)
    if 'X=24\n' not in geo or 'Y=24\n' not in geo:raise ValueError('window origin')
    time.sleep(.45)
    xdo('windowsize',win,str(w),str(h))
    limit=time.monotonic()+75
    requested=False
    while not worker.done() and time.monotonic()<limit:
        if pause and not requested and any(v.stat().st_size==w*h*4 for v in home.glob('*X.rgba')):
            xdo('key','Escape')
            requested=True
        if any(v.stat().st_size==w*h*4 for v in home.glob('*P.rgba')):break
        time.sleep(.03)
    if not worker.done():
        if requested:time.sleep(.4)
        xdo('windowsize','--sync',win,'320','180')
        if requested:
            time.sleep(.30)
            xdo('key','Escape')
def run(name,width,pause=False):
    w,h=width,{1920:1080,2560:1440}[width]
    root=p.new('resize')
    pack=p.location(name)
    home=root/'play'
    with p.lock(False):
        receipt=p.audit(name)
        with g.display(g.env(p.SDK,root/'server'),root/'xvfb',4096,3000) as display,ThreadPoolExecutor(1) as ex:
            play=ex.submit(trials.run,pack/'neverball-s32',pack/'weights.g2',home,3,(320,180),8,72,
                  sdk=p.SDK,private_display=display,deadline=270)
            drive(home,display,w,h,play,pause)
            r=play.result()
        witness=p.check_run(home,r,receipt)
        rows=proof.rows(home)
        large=rows[(rows['w']==w)&(rows['h']==h)&(rows['play']==1)&(rows['applied']==1)]
        observations=[]
        for a in large:
            i=int(a['frame'])
            if not (home/f'{i}P.rgba').exists():continue
            x,y,z,b=[proof.load(home,a,k) for k in 'XYZP']
            raw=sp.check_output([pack/'cpu',pack/'weights.g2',str(w),str(h)],input=proof.floats(x).tobytes())
            expected=proof.codes(np.frombuffer(raw,'<f4').reshape(x.shape))
            visible=int(((y==z).all(-1)&(x!=y).any(-1)).sum())
            delta=int(abs(expected.astype('i2')-y).max())
            presented=int(abs(z.astype('i2')-b).max())
            observations.append(dict(frame=i,tick=int(a['tick']),hashes={k:sha(home/f'{i}{k}.rgba') for k in 'XYZP'},
                visible=visible,expected_max=delta,screen_max=presented,valid=visible>=64 and delta<=1 and not presented))
    out=dict(pause=pause,scope='resize only, no timing, no reference',status=r,identity=witness,size=[w,h],frames=observations,
             observed=any(v['valid'] for v in observations),restored=bool(rows[-1]['w']==320))
    atomic(root/'result.json',out)
    return root,out
if __name__=='__main__':
    import sys
    path,result=run(sys.argv[1],int(sys.argv[2]),'--pause' in sys.argv)
    print(path.relative_to(ROOT),result['observed'],result['restored'],len(result['frames']))
