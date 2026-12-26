"""Exploratory scan of activation on the same static images. Not a held-out test."""
from proxy import *
def options(x,h,p,n,q,z):
    l=(x@np.array([.25,.50,.25]))[...,None]
    sat=np.ptp(x,axis=-1,keepdims=True)
    edge=np.max(abs(x-h),axis=-1,keepdims=True)
    k=smooth(.12,.24,l)
    a=n-p;b=z-q
    low=.10*p+.48*q+1.4*b+.25*a
    high=-.125*p+.72*q+1.5*b
    mild=.25*p+.1875*q+b+.125*a
    alts={'tone':low,'strong':low+.45*(.5*2*q-np.clip(q,-.016,.016)),'ex':low-.0625*(x-h),'soft':low*1.1}
    for key,lo in alts.items():
        v=m.clipc(lo+k*(high-lo))
        for i,j in [(3.5,8),(4,10),(5,12),(6,14)]:
            for weight in (0.,2.):
                t=smooth(i/255.,j/255.,np.maximum(sat,weight*edge))
                yield '%s-%g-%g-%g'%(key,i,j,weight),(k+(1-k)*t)*v
def study(data):
    result={}
    for style in ('standard','natural','cinematic'):
        x,h,a,b,p,n,q,z,n1,n3,base=prep(data,style)
        mask=x@np.array([.25,.5,.25])<=.105
        for key,d in options(x,h,p,n,q,z):
            e=((np.clip(base+d,0.,1.)-n3)*255.)**2
            result.setdefault(key,[]).append([float(np.sqrt(e.mean())),float(np.sqrt(e[mask].mean()))])
        print(style,flush=True)
    ref=json.loads((D/'evidence/image.json').read_text())
    ref=np.array([[s['hybrid']['N3'],s['hybrid']['dark']['rms']] for s in ref.values()])
    for k,r in result.items():
        v=np.array(r)-ref
        if v.max()<.004:print(k,' '.join('%+.4f'%x for x in v.ravel()))
    (D/'evidence/shortlist.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
if __name__=='__main__':study(Path(sys.argv[1]))
