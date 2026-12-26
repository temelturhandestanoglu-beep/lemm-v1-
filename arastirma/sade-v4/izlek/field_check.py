"""Compare packed diagonal inputs against independent full-frame histories."""
from pathlib import Path
import argparse
import sys
sys.dont_write_bytecode=True
import unseen as u
import numpy as np
if not __debug__:raise RuntimeError('Assertions required')
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
r=parser.parse_args().root.resolve()
sys.path[:0]=[str(r/'omuz'),str(r/'eksen'),str(r/'izlek')]
import stage,filament as f,transverse as h,oblique as o
stage.f=u.f=f;stage.h=u.h=h;stage.o=u.o=o;u.stage=stage
u.d=f.load(r/'bagimsiz/directional.py')
q=u.q=u.d.load(r/'koruma/quiet/quiet.py','unseen_quiet')
for s in u.SUITES:
  for idx,plan in enumerate((None,u.design()[6])):
    raw,yy,xx,at,T,old=stage.geometry(s,q)
    args=u.geometry(s,plan)
    lane={'filament':np.isin(q.C,f.X+f.SIDE),'transverse':np.isin(q.R,h.TRACK),'oblique':o.layout(q,f)[1]}[s]
    wall=raw if not plan else u.panel(s,q,plan)
    frames=[]
    for t in range(T):
      if plan is None:arr=old(t)
      else:
        colours=np.array(plan['colours'][s])
        if s=='filament':arr=[f.paint(wall,t,c)for c in colours[0]]
        if s=='transverse':arr=[h.paint(wall,t,c)for c in (colours[:,0],colours[:,1])]
        if s=='oblique':
          mark=np.zeros_like(lane)
          if 4<=t<=16:
            val=f.DY[:,None]*(t-10+np.arange(2))
            mark[o.Y[:,None]+val,o.X[:,None]+f.SIDE[:,None]*val]=True
          arr=[np.where(mark[...,None],c/255.,wall)for c in colours[0]]
      frames.append([wall,*arr])
    for op,phase in zip(q.MODELS,(0,1)):
      z,sl=u.replay(u.inputs([args]),op,phase)
      times=at.ravel()[None,:]+f.AGES[:,None]
      states=[None]*3
      u.d.q=q
      for t,arr in enumerate(frames):
        trials=[]
        for k,img in enumerate(arr):
          a,states[k]=u.d.step(img,op,(t+phase)%2,0.,states[k])
          trials.append(a)
        l,j=np.where(times==t)
        if not len(j):continue
        for mode in (0,1):
          for stream,tr in enumerate(trials):
            if mode:tr=f.hold(tr,trials[0],lane)
            x,p,b,_,slot,other,past,trust,age,mv=tr
            delta=(b-p if slot else p-x)-past
            pad=np.pad(delta,((4,4),(4,4),(0,0)),mode='edge')
            field=.25*(pad[:-8,:-8]+pad[8:,:-8]+pad[:-8,8:]+pad[8:,8:])
            v=field[yy.ravel()[j],xx.ravel()[j]]
            np.testing.assert_array_equal(v,z[l,j,0,stream,mode,19:22])
      print('pass',s,idx,op,phase,flush=True)
