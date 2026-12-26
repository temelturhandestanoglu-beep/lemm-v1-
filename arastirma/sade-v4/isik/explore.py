from picture import *
def more(t):
    x,h,a,b,p,n,q,z,n1,n3,base=t
    l=x@np.array([.25,.5,.25])
    d=(z-q); c=(n-p)
    bright=smooth(.055,.155,l)[...,None]
    weak=smooth(.04,.13,l)[...,None]
    hybrid=.25*p+.1875*q+d+.125*c
    calm=.125*p+.375*q
    small=.5*q+1.4*d
    linear=.5*q+1.4*d+.125*c
    soft=-.125*p+.72*q+1.5*d
    fine=.125*p+.375*q+1.25*d+.125*c
    mixes={'calm':calm,'small':small,'linear':linear,'soft':soft,'fine':fine,
           'taper':(1-bright)*hybrid+bright*soft,'tone':(1-bright)*fine+bright*soft,'mid':(1-bright)*calm+bright*soft,
           'joinFull':hybrid,'half':.5*q+d,'orig':-.125*p+.75*q+1.5*d-.125*c}
    result={k:m.clipc(v) for k,v in mixes.items()}
    for name in ['soft','tone','taper','fine']:
        result[name+'fade']=result[name]*(.6+.4*weak)
    return result
if __name__=='__main__':
    Path('explore.json').write_text(json.dumps(main(Path(sys.argv[1]),more),indent=2,allow_nan=False)+'\n')
