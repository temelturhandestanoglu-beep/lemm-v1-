from picture import *
def more(t):
    x,h,a,b,p,n,q,z,n1,n3,base=t
    l=(x@np.array([.25,.5,.25]))[...,None]
    k=smooth(.12,.24,l)
    w=k+(1-k)*smooth(.03,.08,np.ptp(x,-1,keepdims=True))
    d=z-q
    c=n-p
    result={}
    for name,dark in [('mild',.10*p+.48*q+1.4*d+.25*c),('neutral',.2*p+.32*q+1.2*d+.20*c),('old',.25*p+.1875*q+d+.125*c),('half',.5*q+d),('fix',.10*p+.39*q+1.25*d+.25*c)]:
        bright=-.125*p+.72*q+1.5*d
        for mode,weight in [('light',k),('color',w)]:
            result[name+mode]=m.clipc(dark+(bright-dark)*weight)
    return result
if __name__=='__main__':
    result=main(Path(sys.argv[1]),more)
    for s,d in result.items():
        print(s,[(k,round(z['dark']['rms'],4))for k,z in d.items()])
    Path('spot.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
