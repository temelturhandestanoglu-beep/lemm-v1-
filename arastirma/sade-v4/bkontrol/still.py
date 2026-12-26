"""Previous pinned JPEG data and the same 32 regions. This is an RGB formula simulation."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import methods,settled as prev
from pathlib import Path
import numpy as np,json,sys
def calc(style):
    x,a,b,n1,n3=prev.read(Path(sys.argv[1]),style)
    u=prev.boost(x,a,b);orig=prev.cross(x,a,b,u)
    ret={'V3':prev.score(b+u,n1,n3,b+u),'raw':prev.score(orig,n1,n3,b+u)}
    for name in ('spatial','balanced'):
        result=np.empty_like(b)
        for i in range(0,len(x),100):
            l=max(0,i-1);r=min(len(x),i+101);idx=slice(l,r)
            at=slice(i-l,i-l+min(100,len(x)-i))
            q=b[idx]-a[idx];p=a[idx]-x[idx];z=np.zeros(p.shape[:2])
            for s in (0,1):
                args=(x[idx],a[idx],b[idx],u[idx],s,(p,q)[1-s],(p,q)[s],z+1,z,np.stack([z,z],-1))
                y=getattr(methods,name)(*args)
                if s==0:result[i:i+100]=y[at]
                else:np.testing.assert_array_equal(result[i:i+100],y[at])
        m=ret[name]=prev.score(result,n1,n3,b+u)
        m['changed_pct']=100.*float(np.any(np.rint(prev.region(result)*255)!=np.rint(prev.region(orig)*255),axis=-1).mean())
        m['max_code_change_vs_v3']=float(np.max(abs(result-b-u))*255)
        assert m['max_code_change_vs_v3']<=2.0000001
        m['preserved_gain_pct']=100*(ret['V3']['N3']-m['N3'])/(ret['V3']['N3']-ret['raw']['N3'])
        print(style,name,m,flush=True)
    return ret
output={s:calc(s) for s in ('standard','natural','cinematic')}
Path('still.json').write_text(json.dumps(output,indent=2,allow_nan=False)+'\n')
