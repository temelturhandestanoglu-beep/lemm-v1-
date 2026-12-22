"""Post-hoc motion-only stress probe. Not part of the scoring or the main rule.
Require the winning source address to be >=3 pixels from the losing one.
Include deliberately slow 1/2/3/4 px motion as an independent counterexample.
"""
import csv, sys
import numpy as np
import cv2
from gate import address,detect
from stress import _cases,_counts,_row,_flow
from holdout import KEYS, scene, _shift

def spaced(x,mv):
    hit=np.zeros(x.shape[:3],bool)
    for t in range(1,len(x)):
        y,u,ok=address(mv[t])
        err=abs(x[t]-x[t-1,y,u]).max(-1)
        best=np.full(err.shape,np.inf,'f')
        np.minimum.at(best,(y[ok],u[ok]),err[ok])
        w=ok&(err==best[y,u])
        row,col=np.indices(err.shape)
        # Stable tie-break by row-major address.
        addr=row*err.shape[1]+col
        win=np.full(err.shape,err.size,'i')
        np.minimum.at(win,(y[w],u[w]),addr[w])
        j,i=divmod(win[y,u],err.shape[1])
        gap=np.maximum(abs(j-row),abs(i-col))
        hit[t]=ok&(err>best[y,u]+8/255)&(gap>=3)
    return hit

def slow(k,step):
    c=scene(k)
    empty=scene(k,empty=True)
    x,fg,path=c['x'],c['fg'],c['path']
    for t in range(3,10):
        dx,dy=path[t,0]-path[2,0]
        direction=1 if path[2,1,0]<128 else -1
        dx+=direction*step*(t-2)
        path[t,1]=path[2,1]+[dx,dy]
        fg[t]=_shift(fg[2],dx,dy)
        x[t]=np.where(fg[t,...,None],_shift(x[2],dx,dy),empty['x'][t])
        c['exposed'][t]=~fg[t]&_shift(fg[t-1],*(path[t,0]-path[t-1,0]))
    c['fast'].fill(False)
    return f'slow_{step}',x,_flow(c),c

def main():
    cv2.setNumThreads(1)
    out=csv.writer(sys.stdout,lineterminator='\n')
    out.writerow(['case','gate','pixels','positive','tp','fp','light','light_fp','precision','recall','fpr','light_fpr'])
    sums={}
    for k in KEYS:
        for name,x,mv,labels in [*_cases(k),*(slow(k,i) for i in (1,2,3,4))]:
            basic=detect(x,mv)
            gap=spaced(x,mv)
            assert not (gap&~basic).any()
            for name2,hit in [('fixed',basic),('gap3',gap)]:
                sums.setdefault((name,name2),np.zeros(6,'i8'))[:]+=_counts(hit[3:],labels)
    for (case,gate),counts in sums.items():
        out.writerow(_row(case,gate,counts))

if __name__=='__main__':main()
