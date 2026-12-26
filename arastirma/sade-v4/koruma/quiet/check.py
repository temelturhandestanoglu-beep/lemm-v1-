"""Positive and negative control tests. Optional independent formula comparison."""
from pathlib import Path
import json,sys
import quiet as q
import numpy as np

def hard_switch(x,a,b,u,slot,other,own,trust,age,mv):
    return np.where((trust>.85)[...,None],q.cross(x,a,b,u),b+u)

def main():
    rng=np.random.default_rng(1097)
    x=rng.uniform(.1,.9,(q.H,q.W,3))
    a=q.sat(x+rng.uniform(-.12,.12,x.shape))
    b=q.sat(a+rng.uniform(-.12,.12,x.shape))
    u=q.boost(x,a,b)
    assert np.max(np.abs(u))<=.0195+1e-12
    assert np.all((b+u>=0)&(b+u<=1))
    assert not q.boost(x,a,a).any()
    if len(sys.argv)>1:
        sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
        import cross
        from motion import stress
        np.testing.assert_allclose(stress.boost(x,a,b),u,rtol=0,atol=1e-14)
        np.testing.assert_allclose(cross.run_candidate(x,a,b,u),q.cross(x,a,b,u),rtol=0,atol=1e-14)
        print('Existing proxy equations match')
    seen=0
    for s in q.SCENES:
        for k in q.MODELS:
            store=[None,None]
            for t,ref in enumerate(q.trace(s,k)):
                for phase in q.PHASES:
                    args,st=q.observed(ref,t,phase,k,s,store[phase])
                    x,a,b,u,slot,other,own,trust,age,mv=args
                    assert (slot==((t+phase)&1) and trust.shape==age.shape==(q.H,q.W)
                            and mv.shape==(q.H,q.W,2))
                    assert trust.min()>=0 and trust.max()<=1 and age.min()>=0 and age.max()<=1
                    assert all(not f.flags.writeable for f in args if isinstance(f,np.ndarray))
                    if slot:
                        np.testing.assert_array_equal(a,q.sat(x+other))
                        np.testing.assert_array_equal(b,q.model(a,k))
                    else:
                        np.testing.assert_array_equal(a,q.model(x,k))
                        np.testing.assert_array_equal(b,q.sat(a+other))
                    store[phase]=st
                    seen+=1
    print('checked input shapes, immutable data, fresh and replaced slots:',seen)
    reference=q.run(q.identity)
    for scene,d in reference.items():
        for op,result in d.items():
            assert result['candidate']==result['v3']
    bad=q.run_pair('fixed','wide',q.phase_only)
    assert bad['candidate']['phase']>.3 and bad['candidate']['u8_changes_pct']>0
    assert bad['cross']['phase']==0 and bad['v3']['phase']==0
    assert bad['candidate']['alternating']>.2
    seam=q.run_pair('seam','wide',hard_switch)
    assert seam['candidate']['boundary16']>.2 and seam['v3']['boundary16']==seam['cross']['boundary16']==0
    print('pass identity, alternating and 16-pixel seam controls')
    print('16 seam control',seam['candidate']['boundary16'],seam['candidate']['worst16'])
    print('phase only control',bad['candidate']['temporal'],bad['candidate']['u8_changes_pct'])
if __name__=='__main__':main()
