"""Stationary surfaces. Compare two alternating updates after six warm-up frames."""
from spectrum import D,d,model
from axis import support
from signals import around,pic
import numpy as np,json
def run():
    d.q=d.load(D.parent/'koruma/quiet/quiet.py','quiet_phase')
    original=d.q.model
    x=d.wall(0.)
    res={}
    for op in ('wide','fine','base','alt'):
        d.q.model=model if op in ('base','alt') else original
        prev=None
        frames=[]
        for i in range(8):
            args,prev=d.step(x,op,i%2,0.,prev)
            _,p,q,_,slot,other,past=args[:7]
            frames.append(pic(x,p,q,around(other if slot else p-x),around(x),slot,past=past,diagnose=True,second=support(x)))
        vals=res[op]={}
        for m,a in frames[-1].items():
            b=frames[-2][m]
            change=np.abs(np.rint(a*255.)-np.rint(b*255.))
            vals[m]=dict(n=change.size,changed=int(np.count_nonzero(change)),fraction=float((change>0).mean()),
                         peak=int(change.max()),raw=float(np.abs(a-b).mean()*255.))
            if m!='unguarded':assert vals[m]['changed']==0,(op,m,vals[m])
        print(op,vals['unguarded'])
    assert any(v['unguarded']['changed'] for v in res.values())
    return res
if __name__=='__main__':(D/'evidence/phase.json').write_text(json.dumps(run(),allow_nan=False)+'\n')
