"""Isolated hidden stale B, constant fresh A. A negative result should fail for raw."""
import numpy as np,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'koruma'))
from quiet.quiet import boost
import model
def case(fn):
    x=np.full((32,48,3),.34)
    a=x+4/255
    t=np.ones(x.shape[:2]);mv=np.zeros((*t.shape,2))
    def render(error):
        q=np.full_like(x,4/255)
        q[7:22,12:36]+=np.array([12,-8,6])*error/255
        b=a+q; u=boost(x,a,b)
        return fn(x,a,b,u,0,q,a-x,t,t*0,mv)
    return np.abs(render(1)-render(0))*255
if __name__=='__main__':
    if len(sys.argv)==1:fn=model.raw
    else:
        import methods
        fn=getattr(methods,sys.argv[1])
    base=case(lambda x,a,b,u,*_:b+u)
    diff=case(fn)
    print('V3 vs candidate inside patch RMS',*(np.sqrt(np.mean(z[10:18,16:31]**2)) for z in (base,diff)),flush=True)
    assert (diff[:4]==0).all()
    assert np.mean(diff[10:18,16:31]**2)<=np.mean(base[10:18,16:31]**2),'extra ghost in hidden B'
