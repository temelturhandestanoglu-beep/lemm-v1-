from picture import *
def more(t):
    x,h,a,b,p,n,q,z,n1,n3,base=t
    l=(x@np.array([.25,.5,.25]))[...,None]
    d=(z-q); c=(n-p)
    # Keep high frequency detail; only the spatially constant component fades
    # when both input brightness and input chroma are low.
    k=smooth(.120,.240,l)
    col=np.max(x,axis=-1,keepdims=True)-np.min(x,axis=-1,keepdims=True)
    mid=np.minimum(1,k+(1-k)*smooth(.030,.080,col))
    r=-(.125*p)+.72*q+1.5*d
    hot=.125*p+.375*q+1.25*d+.125*c
    result={}
    for name,w in (('lum',k),('sat',mid)):
        result[name+'dc']=m.clipc(w*(-.125*p+.72*q)+1.5*d)
        result[name+'hi']=m.clipc(w*(-.125*p+.72*q+1.5*d)+(1-w)*hot)
        for a0 in (0.,.25,.5,.75):
            result[name+str(a0)]=m.clipc(r)*(a0+(1-a0)*w)
    return result
if __name__=='__main__':
    Path('extra2.json').write_text(json.dumps(main(Path(sys.argv[1]),more),indent=2,allow_nan=False)+'\n')
