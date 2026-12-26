"""Check colour and edges on the frozen 32 tiles, plus a second spatial slice of the same scene."""
from proxy import *
from picture import formula as original
def sub(v,phase):
    i,j=np.indices((8,16))
    return v[:960].reshape(8,120,16,120,3).swapaxes(1,2)[:,:,6:114,6:114][(j+2*i)%4==phase]
def probe(style,data):
    x,a,b,n1,n3=st.read(data,style)
    base=b+st.boost(x,a,b)
    p,n,q,z=mix.parts(a-x,b-a)
    h=.25*sum(m.star(x))
    out={}
    for phase in [2,3]:
        cur=out[str(phase)]={}
        t=[sub(v,phase) for v in [x,h,a,b,p,n,q,z,n1,n3,base]]
        l,old=original(t)
        ds={'V3':0.,'hybrid':old['hybrid'],'weave':finalgrid.final(t)['balanced']}
        ds.update(formula(t[0],*t[4:8],[sub(v,phase) for v in m.star(q)]))
        mask=l<=.105
        edge=np.max(abs(t[0]-t[1]),-1)>=5/255.
        def rms(e):return float(np.mean(e*e)**.5)
        def error(d):return (np.clip(t[-1]+d,0.,1.)-t[-2])*255.
        h0=(error(ds['hybrid'])**2).mean((1,2,3))
        for key,d in ds.items():
            e=error(d)
            color=e[...,[0,2]]-e[...,1:2]
            grad=e[:,:,1:]-e[:,:,:-1]
            r=dict(N3=rms(e),dark=rms(e[mask]),color=rms(color[mask]),edge=rms(e[mask&edge]),
                   horizontal=rms(grad[mask[:,:,1:]&mask[:,:,:-1]]),worse=int(((e*e).mean((1,2,3))>h0+1e-9).sum()))
            cur[key]=r
            if phase==3:
                other=json.loads((D/'evidence/image.json').read_text())[style][key]
                assert abs(r['N3']-other['N3'])<1e-10 and abs(r['dark']-other['dark']['rms'])<1e-10
            if key in ('hybrid','weave','band','calm','balance'):print(phase,style,key,*(round(v,5)for v in r.values()),flush=True)
    return out
if __name__=='__main__':
    out={k:probe(k,Path(sys.argv[1])) for k in ['standard','natural','cinematic']}
    (D/'evidence/colour.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
