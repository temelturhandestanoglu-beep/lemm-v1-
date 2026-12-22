"""Only development inputs 20..29,40..47. Score the two early frames."""
from measure import sources,stable,shift,_flow
from bol.score import lab
from gate import detect,track,local_style
from second import limits
from pathlib import Path
import numpy as np,csv,sys
def read(k,mode,c):
    base=Path('bol/live' if k<40 else 'lab/cache')
    with np.load(base/f'{mode}{k}.npz') as z:
        frames=z['frames'][:,1,:5].astype('f')
    x=c['x'][:5]
    m=_flow(c)[:5]
    age=track(detect(x,m),m)
    o=[]
    for s in frames:
        local=local_style(x,m,s,age)
        o.append(dict(Sade=s,Komsu=local,**limits(x,m,s,age,local,['Soft','Quiet','Bound','Sparse','Blend','Shrink'])))
    return o

def main():
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['scene','phase','age','method','direct','inverse','power','change'])
    for k in [26,27,43,45,47,44,20,21,22,23,24,25,28,29,40,41,42,46]:
        c,e,m=sources(k);mask=stable(c)
        def extract(frame,t):
            return shift(frame,*(c['path'][3,0]-c['path'][t,0]))[mask]
        axis=extract(lab(c['x'][2]),2)-extract(lab(c['x'][3]),3)
        axis/=np.maximum(np.linalg.norm(axis,axis=1,keepdims=True),1e-6)
        for ph,(a,b) in enumerate(zip(read(k,'obj',c),read(k,'twin',m))):
            for t in (3,4):
                for name in a:
                    v=extract(lab(a[name][t])-lab(b[name][t]),t)
                    q=(v*axis).sum(-1)
                    writer.writerow([k,ph,t-2,name,np.mean(q>=2.3)*100,np.mean(q<=-2.3)*100,
                        np.mean(np.maximum(np.linalg.norm(v,axis=1)-1,0)),np.mean(abs(extract(a[name][t]-a['Sade'][t],t)))*255])
        sys.stdout.flush()
if __name__=='__main__':main()
