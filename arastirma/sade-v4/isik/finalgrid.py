from picture import *
def final(t):
    x,h,a,b,p,n,q,z,n1,n3,base=t
    l=(x@np.array([.25,.5,.25]))[...,None]
    k=smooth(.12,.24,l)
    d=z-q
    c=n-p
    sharp=np.max(abs(x-h),-1,keepdims=True)
    sat=np.ptp(x,-1,keepdims=True)
    detail=smooth(2./255.,10./255.,np.maximum(2.*sharp,sat))
    w=k+(1-k)*detail
    dark=.10*p+.48*q+1.4*d+.25*c
    hybrid=.25*p+.1875*q+d+.125*c
    soft=-.125*p+.72*q+1.5*d
    return {name:w*m.clipc(dark+k*(v-dark)) for name,v in [('balanced',hybrid),('focus',soft),('middle',.5*(soft+hybrid))]}
if __name__=='__main__':
    out=main(Path(sys.argv[1]),final)
    for s,v in out.items():
        assert abs(v['focus']['N3']-json.loads(Path('filter.json').read_text())[s]['mild10']['N3'])<1e-10
    Path('finalgrid.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
