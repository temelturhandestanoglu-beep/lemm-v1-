"""Photometric check. The 4 disjoint tile groups all come from the same JPEG scene."""
from candidates import *
from picture import formula as original
import json
def sub(v,phase):
    i,j=np.indices((8,16))
    return v[:960].reshape(8,120,16,120,3).swapaxes(1,2)[:,:,6:114,6:114][(j+2*i)%4==phase]
def probe(style,data):
    x,a,b,n1,n3=old.st.read(data,style)
    base=b+old.st.boost(x,a,b)
    p,n,q,z=mix.parts(a-x,b-a)
    h=.25*sum(m.star(x))
    prev=json.loads((D.parent/'denge/evidence/colour.json').read_text())[style]
    out={}
    for phase in (3,2,1,0):
        cur=out[str(phase)]={}
        t=[sub(v,phase) for v in [x,h,a,b,p,n,q,z,n1,n3,base]]
        l,ref=original(t)
        nb=[sub(v,phase) for v in m.star(q)]
        nx=[sub(v,phase) for v in m.star(x)]
        np.testing.assert_allclose(.25*sum(nx),t[1],atol=1e-14,rtol=0)
        np.testing.assert_allclose(.25*sum(nb),t[7],atol=1e-14,rtol=0)
        bal,extras=pieces(t[0],*t[4:8],nb,nx)
        ds={'V3':0.,'hybrid':ref['hybrid'],'balance':bal,**extras}
        mask=l<=.105
        edge=np.max(abs(t[0]-t[1]),-1)>=5/255.
        def rms(e):return float(np.mean(e*e)**.5)
        def error(d):return (np.clip(t[-1]+d,0.,1.)-t[-2])*255.
        h0=(error(ds['hybrid'])**2).mean((1,2,3))
        for key,d in ds.items():
            assert np.max(abs(d))<=2./255.+1e-12
            e=error(d)
            color=e[...,[0,2]]-e[...,1:2]
            grad=e[:,:,1:]-e[:,:,:-1]
            r=dict(N3=rms(e),N1=rms((np.clip(t[-1]+d,0.,1.)-t[-3])*255.),dark=rms(e[mask]),color=rms(color[mask]),edge=rms(e[mask&edge]),
                   horizontal=rms(grad[mask[:,:,1:]&mask[:,:,:-1]]),worse=int(((e*e).mean((1,2,3))>h0+1e-9).sum()),
                   count=int(l.size),dark_count=int(mask.sum()))
            cur[key]=r
            if phase>=2 and key in ('V3','hybrid','balance'):
                for metric,expected in prev[str(phase)][key].items():assert abs(r[metric]-expected)<1e-9
        print(style,phase,*(round(z['N3'],5) for z in cur.values()),flush=True)
    return out
if __name__=='__main__':
    results={s:probe(s,Path(sys.argv[1])) for s in ('standard','natural','cinematic')}
    (D/'evidence/images.json').write_text(json.dumps(results,indent=1,allow_nan=False)+'\n')
