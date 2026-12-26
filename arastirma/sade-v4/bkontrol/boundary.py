"""An observational collision, only for the current reduced display ABI on a flat RGB patch."""
from pathlib import Path
import json,numpy as np
import methods as m,mix,witness
from quiet.quiet import boost
def obs(read):
    x=np.full((9,9,3),.4)
    a=x+4/255.;q=x*0+read/255.;b=a+q
    t=x[:,:,0]*0+1
    return x,a,b,boost(x,a,b),0,q,a-x,t,t*0,np.zeros((*t.shape,2))
def examine():
    low=obs(4.);high=obs(9.)
    # All supplied values in a clean 9-code patch and a 4-code patch with
    # an undetectable +5 B read error are identical, including the neighbourhood.
    wrong=obs(4.+5.)
    for u,v in zip(high,wrong):np.testing.assert_array_equal(u,v)
    out={}
    for name,f in [('V3',lambda x,a,b,u,*_:b+u),('raw',m.raw),('spatial',m.spatial),
                   ('balanced',m.balanced),('anchor',mix.anchor),('ac',mix.ac),
                   ('hybrid',mix.hybrid),('corrected',witness.corrected)]:
        y,z,r=[f(*v) for v in (low,high,wrong)]
        np.testing.assert_array_equal(z,r)
        out[name]=dict(low=255*y[4,4,0],high=255*z[4,4,0],jump=255*abs(r[4,4,0]-y[4,4,0]))
    extra=out['raw']['jump']-out['V3']['jump']
    assert abs(extra-.95)<1e-10
    assert abs(out['ac']['jump']-out['V3']['jump'])<1e-10
    return dict(methods=out,minimum_uniform_deviation=extra/2)
if __name__=='__main__':
    r=examine()
    print(r)
    Path('boundary.json').write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
