"""CPU proxy with V3 wall repair and gap signal unavailable. Compare spatial terms only."""
from picture import *
def parts(x,p,n,q,z):
    l=(x@np.array([.25,.5,.25]))[...,None]
    c=np.ptp(x,axis=-1,keepdims=True)
    w=smooth(.120,.240,l)
    w=w+(1-w)*smooth(.030,.080,c)
    shade=smooth(.105,.205,l)
    offset=-.125*p+.72*q
    detail=1.5*(z-q)
    return dict(chroma=w*m.clipc(offset+detail),lean=m.clipc(w*offset+detail),
                repair=m.clipc(.25*p+.1875*q+(.125*(n-p)+(z-q))),
                shade=shade*m.clipc(.125*(p+n)+z-q+.1875*q))
def adapt(t):
    x,h,a,b,p,n,q,z,*_=t
    return parts(x,p,n,q,z)
def all_y(t):
    x,A,B,u,s,other,own,trust,age,mv=t
    p,q=(A-x,other) if s==0 else (other,B-A)
    a,n,b,z=mix.parts(p,q)
    extra=parts(x,a,n,b,z)
    base=B+u
    hybrid=m.clipc(.125*(a+n)+z-b+.1875*b)
    ds=np.stack([hybrid,extra['shade'],extra['repair'],extra['chroma'],extra['lean']])
    y=np.concatenate([base[None],np.clip(base+ds,0,1)])
    assert np.isfinite(y).all() and abs(y[1:]-y[0]).max()<2/255.+1e-12
    return y
def chroma(*t):return all_y(t)[4]
def lean(*t):return all_y(t)[5]
def shade(*t):return all_y(t)[2]
if __name__=='__main__':
    r=main(Path(sys.argv[1]),adapt)
    for s,t in r.items():
        for key,other in [('repair','hybrid'),('join','shade')]:assert abs(t[key]['N3']-t[other]['N3'])<1e-9
        for k,name in [('chroma','sat0.0'),('lean','satdc')]:
            for metric in ['N1','N3','worse']:
                assert abs(t[k][metric]-json.loads((here/'extra2.json').read_text())[s][name][metric])<1e-9
    Path('picture.json').write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
