"""Protect flat, nearly achromatic shadows only. Explore using X, never the shaded output."""
from picture import *
def extra(t):
    x,h,a,b,p,n,q,z,n1,n3,base=t
    l=(x@np.array([.25,.5,.25]))[...,None]
    k=smooth(.12,.24,l)
    d=z-q
    c=n-p
    sharp=np.max(abs(x-h),-1,keepdims=True)
    sat=np.ptp(x,-1,keepdims=True)
    result={}
    for name,tone in [('mild',.10*p+.48*q+1.4*d+.25*c),('mid',.2*p+.32*q+1.2*d+.2*c),('orig',.25*p+.1875*q+d+.125*c)]:
        for full in (8,10,12):
            detail=smooth(2.0/255.,float(full)/255.,np.maximum(2.*sharp,sat))
            v=tone+k*(-.125*p+.72*q+1.5*d-tone)
            result[name+str(full)]=m.clipc(v)*(k+(1-k)*detail)
    return result
if __name__=='__main__':
    result=main(Path(sys.argv[1]),extra)
    for s,d in result.items():
        print(s,[(k,round(z['dark']['rms'],4),round(z['retain'],1))for k,z in d.items()])
    Path('filter.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
