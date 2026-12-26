"""Exploratory single-scene chroma fit, subsampled. Only normal equations for the research screen."""
import numpy as np
from still import st,sub,around,pic,Path,sys
def opp(x):return x-x.mean(-1,keepdims=True)
def diff(e):return e[..., [0,2]]-e[...,1:2]
def grid(folder):
    rows=[]
    for style in ('standard','natural','cinematic'):
        x,p,q,_,goal=st.read(folder,style)
        other=around(p-x);avg=around(x)
        ref=q+st.boost(x,p,q)
        for g in (3,2,1,0):
            cut=lambda z:sub(z,g).reshape(-1,3)[::9]
            a,b,c,y,n,m,v=[cut(z) for z in (x,p,q,goal,other,avg,ref)]
            base=pic(a,b,c,n,m)['luma']
            sel=(a@np.array([.25,.5,.25]))<=.105
            f=np.stack([diff(z[sel]).ravel() for z in [b-a,c-b,n-(b-a),a-m,a,base-y]],axis=-1)
            gram=f.T@f/len(f)*255**2
            denom=(diff(v[sel]-y[sel])*255)**2
            rows.append([gram,denom.mean()])
    return rows
if __name__=='__main__':
    data=grid(Path(sys.argv[1]))
    g=np.stack([v[0]for v in data]);r=np.array([v[1] for v in data])
    for cols in [[0,1],[0,1,2],[0,1,2,3],[0,1,2,3,4]]:
        best=None
        for i in range(1,50):
            h=g.sum(0)+(g[6]+g[7])*i
            x=np.zeros(6);x[-1]=1
            x[cols]=np.linalg.solve(h[cols][:,cols],-h[cols,-1])
            err=np.sqrt(x@g@x)-np.sqrt(r)
            if best is None or err.max()<best[0]:best=err.max(),x,err
        print(cols,np.round(best[1],4),np.round(best[2],4),flush=True)
