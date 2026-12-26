"""CPU display equivalents at full support. No wall, Look or gap signals available here."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'isik'))
import advanced as adv
from picture import m,smooth,mix,st,np,prep,score
import finalgrid
NAMES=['V3','hybrid','weave','split','band','leanfix','clip2','clip1','clipsoft','calm','bound','balance']
def formula(x,a,n,b,z,nb):
    k=smooth(.12,.24,x@np.array([.25,.50,.25]))[...,None]
    spread=np.ptp(x,-1,keepdims=True)
    light=k+(1.-k)*smooth(.030,.080,spread)
    narrow=k+(1.-k)*smooth(4./255.,12./255.,spread)
    A=n-a
    dc=.10*a+.48*b
    dc=dc+k*(.25*a+.1875*b-dc)
    def combine(B,w=light):
        return m.clipc(w*dc+(1.4-.4*k)*B+(.25-.125*k)*A)
    def bounded(limit):
        return .25*sum(np.clip(r-b,-limit/255.,limit/255.) for r in nb)
    u,v,w,t=nb
    trimmed=.5*(np.maximum(np.minimum(u,v),np.minimum(w,t))+np.minimum(np.maximum(u,v),np.maximum(w,t)))
    def center(B):
        low=.10*a+.48*b+1.4*B+.25*A
        high=-.125*a+.72*b+1.5*B
        w=k+(1-k)*smooth(3.5/255.,8./255.,spread)
        return w*m.clipc(low+k*(high-low))
    g=smooth(5./255.,14./255.,spread)
    h=smooth(3.001/255.,5./255.,spread)
    B=z-b
    c=g*(.45*a-.95*b)+h*(.625*A-.25*B)
    dark=g*(-.125*a+.95*b)+1.75*h*B+c-np.mean(c,axis=-1,keepdims=True)
    bright=.25*a+.32*b+B+.125*A
    clamped=bounded(2)
    return dict(split=combine(z-b),band=combine(z-b,narrow),
                leanfix=m.clipc(light*(-.125*a+.72*b)+1.5*(z-b)),
                clip2=combine(clamped),clip1=combine(bounded(1)),clipsoft=combine(trimmed-b),
                calm=center(B),bound=center(clamped),balance=m.clipc(dark+k*(bright-dark)))
def batch(t):
    x,A,B,u,s,other,own,trust,age,mv=t
    p,q=(other,B-A) if s else (A-x,other)
    a,n,b,z=mix.parts(p,q)
    ds=formula(x,a,n,b,z,m.star(b))
    return {k:np.clip(B+u+d,0.,1.) for k,d in ds.items()}
def render(t):
    y=np.concatenate((adv.display(t)[[0,1,3]],np.stack(list(batch(t).values()))))
    assert len(y)==len(NAMES) and np.isfinite(y).all() and abs(y[1:]-y[0]).max()<=2/255.+1e-11
    return y
def still(data):
    r={}
    for style in ('standard','natural','cinematic'):
        t=prep(data,style)
        def add(t):
            x,h,a,b,p,n,q,z,*_=t
            # Use the original full-frame neighbours, including the 1-px halo of every crop.
            _,fa,fb,*_=st.read(data,style)
            nb=[st.region(v) for v in m.star(np.clip(.5*(fb-fa),-.0195,.0195))]
            np.testing.assert_allclose(.25*sum(nb),z,rtol=0,atol=1e-12)
            out=formula(x,p,n,q,z,nb)
            neutral=(np.ptp(x,-1)<=3.00001/255)&((x@np.array([.25,.5,.25]))<.12)
            print('neutral',style,int(neutral.sum()),flush=True)
            for name in ('calm','bound','balance'):assert np.max(abs(out[name][neutral]))==0.
            return {'weave':finalgrid.final(t)['balanced'],**out}
        cur=score(t,style,add)
        for name,reference,file in [('weave','balanced','finalgrid'),('leanfix','lean','picture')]:
            old=json.loads((D.parent/('isik/'+file+'.json')).read_text())[style][reference]
            for c in ('N3','N1','worse'):assert abs(cur[name][c]-old[c])<1e-9
        r[style]={k:cur[k] for k in NAMES}
    (D/'evidence/image.json').write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
def stream():
    l=adv.l
    l.e.N=4096
    l.e.prior.scene=l.scene
    l.e.validate=adv.check
    l.e.all_methods=render
    data={f'{op}/{phase}':l.e.stream(op,phase) for op in l.q.MODELS for phase in (0,1)}
    avg={k:np.mean([v[k]['rms'] for v in data.values()],axis=0).tolist() for k in next(iter(data.values()))}
    for k,v in avg.items():
        print(k,[round(z,5) for z in v])
        prior=json.loads((D.parent/'isik/advance-long.json').read_text())['mean'][k]
        np.testing.assert_allclose(v[:3],np.array(prior)[[0,1,3]],rtol=0,atol=1e-12)
    (D/'evidence/stream.json').write_text(json.dumps(dict(length=l.e.N,methods=NAMES,mean=avg,results=data),indent=2,allow_nan=False)+'\n')
if __name__=='__main__':
    if sys.argv[1]=='long':stream()
    else:still(Path(sys.argv[1]))
