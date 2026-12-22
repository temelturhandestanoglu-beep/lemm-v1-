"""Decompose same-frame twin differences into changes on either branch.
A 3x3 Lab neighbourhood can include other pixels even if its centre is unmodified.
"""
import numpy as np
from measure import sources,fast,stable,write,shift,Path
from bol.score import lab,avg
def decompose(k):
    c,e,m=sources(k)
    same=stable(c)
    path=c['path'][:,0]
    def get(a,t):return shift(a,*(path[3]-path[t]))[same]
    direction=get(lab(c['x'][2]),2)-get(lab(c['x'][3]),3)
    direction/=np.maximum(np.linalg.norm(direction,axis=1,keepdims=True),1e-6)
    for ph in (0,1):
        a,b=fast(k,'obj',c,ph),fast(k,'twin',m,ph)
        for t in (3,4):
            def pair(side):
                return [get(lab(side[tag][t]),t) for tag in ['Sade','Komsu']]
            s,o=pair(a)
            z,u=pair(b)
            def project(d):return (d*direction).sum(1)
            old,now=project(s-z),project(o-u)
            raw=project(o-s)
            mate=project(z-u)
            assert np.max(abs(now-old-raw-mate))<.0002
            added=(now>=2.3)&(old<2.3)
            removed=(now<2.3)&(old>=2.3)
            x=get(c['x'][t],t)
            def change(q):
                return avg(abs(get(q[t],t)-x))*255
            def conditional(d):return avg(d[added]) if added.any() else 0.
            yield dict(scene=k,phase=ph,age=t-2,n=len(now),old_pct=100*avg(old>=2.3),
                       new_pct=100*avg(now>=2.3),added_pct=100*avg(added),removed_pct=100*avg(removed),
                       moved_branch=conditional(raw),mate_branch=conditional(mate),
                       original_axis=conditional(old),changed_axis=conditional(now),
                       abs_style_before=change(a['Sade']),abs_style_after=change(a['Komsu']),
                       abs_mate_before=change(b['Sade']),abs_mate_after=change(b['Komsu']))
if __name__=='__main__':
    rows=[]
    for k in [26,27,*range(40,48)]:
        if (k<40 or Path(f'lab/cache/twin{k}.npz').exists()):
            rows.extend(decompose(k))
    write(Path('lab/failures.csv'),rows)
