"""CPU-only ablation: remove the last spatial control. The centre is unchanged, even when the other three taps agree."""
import json,sys
from pathlib import Path
D=Path(__file__).resolve().parent
import numpy as np
import axis as formulas
def check():
    from toneprobe import load
    import terrain
    q=load(D.parent/'koruma/quiet/quiet.py','solo_validation')
    terrain.names=['V3','solo']
    terrain.axis=sys.modules[__name__]
    n=0
    for model in q.MODELS:
        for k,z in terrain.fields(q,model):
            x=z[...,1,:]
            np.testing.assert_array_equal(x[1],x[0])
            np.testing.assert_array_equal(x[2],x[0])
            n+=x[0].size//3*2
    return n
def still(data):
    from still import st,sub,rms
    prior=json.loads((D/'evidence/tiles.json').read_text())
    out={}
    for style in prior:
        x,p,q,_,goal=st.read(data,style)
        v3=q+st.boost(x,p,q)
        for i in range(4):
            a,b,c,target,ref=[sub(f,i)for f in (x,p,q,goal,v3)]
            d=axis(a,b,c)
            e=(d-target)*255.
            dark=a@np.array([.25,.50,.25])<=.105
            assert abs(rms(e[dark])-prior[style][str(i)]['shield']['dark'])<1e-9
            out[style+'/'+str(i)]=dict(N3=rms(e),dark=rms(e[dark]),worse=int(np.sum((e**2).mean((1,2,3))>((ref-target)**2*255**2).mean((1,2,3))+1e-9)))
    return out
def axis(x,p,q):
    # For static centre-only evaluation the cleared motion confidence is mathematically zero.
    a=p-x;b=q-p
    h=(-2*a+b-formulas.grey(a))/64.
    h=h*np.minimum(1.,(1.5/255.)/np.maximum(formulas.peak(h),1e-7))
    day=formulas.smooth(28/255.,64/255.,(x@np.array([.25,.5,.25]))[...,None])
    spread=np.ptp(x,axis=-1,keepdims=True)
    fixed=.20*a+formulas.grey(.125*a+.25*b)+h
    floor=(.625*b-.075*a-np.clip(.625*(b-a),-1.5/255.,1.5/255.))*(.5+.5*day)
    level=formulas.mix(floor,fixed,(1.-day)*formulas.smooth(3.25/255.,9./255.,spread))
    v=level-(1.-day)*.36*(1.-formulas.smooth(10/255.,20/255.,spread))*formulas.chrom(a+b+level)
    room=np.maximum(0.,np.where(v>0.,1.-q,q)-.60/255.)
    return q+np.sign(v)*np.minimum(np.minimum(room,np.minimum(14/255.,np.minimum(q,1.-q))),abs(v))
if __name__=='__main__':
    sys.path.insert(0,str(D.parent/'omuz'))
    z=np.random.default_rng(703).random((3,56,52,3))
    np.testing.assert_allclose(axis(*z),formulas.pic(*z,z[1]-z[0],z[0])['prism'],atol=1.e-10,rtol=0.)
    values=still(Path(sys.argv[1]))
    # The diagnostic only uses static frames for which the two formulas are equivalent.
    def batch(t):
        return dict(solo=axis(*t[:3]))
    count=check()
    (D/'evidence/solo.json').write_text(json.dumps(dict(blank_comparisons=count,tiles=values),indent=1,allow_nan=False)+'\n')
    print(count,'unchanged centres')
