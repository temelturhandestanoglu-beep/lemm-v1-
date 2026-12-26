"""Disprove generalization from a flat panel. Keep centre, measured local contributions and phase fixed."""
from toneprobe import np,Path,sys,Y,TONES,PAIRS,load,tile,panel,json,HERE
import axis
def fields(q,op):
    x=panel()
    z=tile(x,5)
    one=q.model(z,op)
    two=q.model(one,op)
    a=tile(one[2::5,2::5]-x,3)
    b=tile(two[2::5,2::5]-one[2::5,2::5],3)
    blank=tile(x,3)
    valid=np.ones(blank.shape[:2])
    mv=np.zeros((*valid.shape,2))
    def evaluate(img):
        p=np.clip(img+a,0.,1.)
        r=np.clip(p+b,0.,1.)
        args=(img,p,r,None,0,b,a,valid,1.-valid,mv)
        v=axis.batch(args)
        assert list(v)==names[1:]
        sel=lambda y:y[1::3,1::3]
        np.testing.assert_array_equal(sel(img),x)
        np.testing.assert_array_equal(sel(p),sel(blank+a))
        np.testing.assert_array_equal(sel(r),sel(blank+a+b))
        return np.stack([sel(r+q.boost(img,p,r)),*[sel(x)for x in v.values()]],-2)
    loc=[(1,2),(2,1),(1,0),(0,1)]
    def fixed(dx):
        plain=blank.copy()
        for (i,j),s in zip(loc,(1.,-.75,-1.,.5)):
            plain[i::3,j::3]=np.clip(x+s*dx/255.,0.,1.)
        return plain
    for texture,num in ((0,1),(0,2),(0,3),(0,4),(8,2),(16,1),(16,2),(32,1),(32,2)):
        grid=fixed(texture)
        ref=evaluate(grid)
        pair=[]
        for j in (0,1):
            img=grid.copy()
            for r,c in loc[:num]:img[r::3,c::3]=np.tile(PAIRS[:,j],(len(TONES),1))/255.
            if not j:L=img@q.L
            else:np.testing.assert_allclose(L,img@q.L,rtol=0,atol=3e-16)
            pair.append(evaluate(img))
        np.testing.assert_allclose(pair[0][...,0,:],pair[1][...,0,:],rtol=0,atol=1e-12)
        yield str(texture)+'/'+str(num),np.stack([ref,*pair])

def stats(x):
    diff=x[...,[0,2]]-x[...,1:2]
    y=abs(diff).max(-1).reshape(-1,len(names))
    mask=y[:,0:1]<1e-10
    return dict(n=len(y),stable=int(mask.sum()),new_over1=((y>1.0000000001)&mask).sum(0).tolist(),
        over1=(y>1.0000000001).sum(0).tolist(),changed=(y>1.e-10).sum(0).tolist(),peak=y.max(0).tolist())
if __name__=='__main__':
    names=json.loads((HERE/'evidence/toneprobe.json').read_text())['names']
    q=load(HERE.parent/'koruma/quiet/quiet.py','quiet_stress')
    a,b=[dict(fields(q,m)) for m in q.MODELS]
    table={}
    for k in a:
        z=np.stack([a[k],b[k]],1)
        table[k]={}
        for code,x in [('raw',255.*z),('fp16_rgb8',np.rint(z.astype(np.float16).astype(float)*255.))]:
            table[k][code]=dict(hue=stats(x[1]-x[2]),empty=stats(x[1:]-x[0]))
        r=table[k]['fp16_rgb8']
        print(k,r['hue']['n'],r['hue']['changed'][-1],r['empty']['stable'],r['empty']['new_over1'][-1],r['empty']['peak'][-1],flush=True)
    (HERE/'evidence/terrain.json').write_text(json.dumps(dict(names=names,groups=table),allow_nan=False)+'\n')
