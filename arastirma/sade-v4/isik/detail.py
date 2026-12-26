"""Measure dark-region N3, chroma and gradient errors. Compare against the *original* hybrid too."""
from reduced import *
import finalgrid
def run(s,data):
    t=prep(data,s)
    l,d=formula(t)
    d.update(adapt(t))
    end=finalgrid.final(t)
    d.update(weave=end['balanced'],agree=end['balanced'],resolve=end['focus'])
    x,h,a,b,p,n,q,z,n1,n3,base=t
    shade=l<=.105
    edge=np.max(abs(x-h),-1)>=5/255.
    def stats(image):
        err=(image-n3)*255.
        chroma=err[...,[0,2]]-err[...,1:2]
        grad=(err[:,:,1:]-err[:,:,:-1])
        def rms(y):return float(np.mean(np.square(y))**.5)
        return {key:dict(count=int(band.sum()),rgb=rms(err[band]),color=rms(chroma[band]),horizontal=rms(grad[band[:,:,1:]&band[:,:,:-1]]),
                         pixel99=float(np.percentile(np.abs(err[band]).max(-1),99)),rounded=rms(np.rint(image[band]*255.)-np.rint(n3[band]*255.)))
                for key,band in [('all',np.ones_like(shade)),('dark',shade),('dark_edge',shade&edge),('dark_other',shade&~edge),('lit',~shade)]}
    out={}
    for name,delta in d.items():
        y=np.clip(base+delta,0.,1.)
        r=out[name]=stats(y)
        if name in ('weave','agree','resolve'):
            source=json.loads(Path('finalgrid.json').read_text())[s]['focus' if name=='resolve' else 'balanced']
        else:source=json.loads(Path('picture.json').read_text())[s][name]
        assert abs(r['all']['rgb']-source['N3'])<1e-10 and abs(r['dark']['rgb']-source['dark']['rms'])<1e-10
        for k in ['N3','N1','worse','worst','retain']:r[k]=source[k]
        q0=(((y-n3)*255)**2).mean((1,2,3))
        old=((np.clip(base+d['hybrid'],0.,1.)-n3)*255)**2
        r['above_hybrid']=int((q0>old.mean((1,2,3))+1e-9).sum())
    for k in ['V3','hybrid','repair','lean','weave','resolve']:
        r=out[k]
        print(s,k,'dark/edge/color/gradient, above hybrid',round(r['dark']['rgb'],4),round(r['dark_edge']['rgb'],4),round(r['dark']['color'],4),round(r['dark']['horizontal'],4),r['above_hybrid'],flush=True)
    return out
if __name__=='__main__':
    data=Path(sys.argv[1])
    results={s:run(s,data) for s in ('standard','natural','cinematic')}
    Path('evidence/detail.json').write_text(json.dumps(results,indent=1,allow_nan=False)+'\n')
