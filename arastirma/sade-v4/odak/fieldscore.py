"""Out-of-family clean-pair comparison of frozen solutions. No parameter selection."""
import sys
import numpy as np
import loopshade as l
import prismfield as f
import orbitfit as o
import rgbprojection as rgb
from summary import read,sha,write,D
EPS=1.e-9
CODES=('continuous','stored')
CONTROLS=('Q','V3','shield','hazel','aspen','olive','plum')
TAGS=[k+'/'+str(a)for k in o.KEYS for a in o.WEIGHTS]
NAMES=(*CONTROLS,*TAGS)

def centre(a):
    return a[f.MARGIN:-f.MARGIN,f.MARGIN:-f.MARGIN]

def measure(y,z,q):
    e=255.*(y-z)
    u=255.*(y-q)
    v=255.*(z-q)
    dot=(u*v).sum(-1)
    a,b=np.linalg.norm(u,axis=-1),np.linalg.norm(v,axis=-1)
    valid=(a>EPS)&(b>EPS)
    cos=dot[valid]/(a[valid]*b[valid])
    light=e@np.array([.2126,.7152,.0722])
    detail=np.sqrt(.5*sum(np.mean(np.diff(light,axis=i)**2)for i in (0,1)))
    idx=np.unravel_index(abs(e).argmax(),e.shape)
    return dict(rms=float(np.mean(e*e)**.5),mae=float(np.mean(abs(e))),detail=float(detail),
                peak=float(abs(e[idx])),at=list(map(int,idx)),defined=int(valid.sum()),zero=int((b<=EPS).sum()),
                silent=int(((a<=EPS)&(b>EPS)).sum()),reverse=int((cos<0.).sum()),cosine_sum=float(cos.sum()))

def show(x,p,q,m,laws):
    flat=tuple(v.reshape(-1,3)for v in (x,p,q))
    grey,hue=o.base(*flat)
    predictions={}
    for law,c in o.actions(p-x,q-p).items():
        g,h=o.add(grey,hue,c.reshape(-1,3))
        for param,t in laws[law]['trials'].items():
            d=o.output(g,h,np.array(t[-1]['w'])).reshape(x.shape)
            predictions[law+'/'+param]=q+rgb.protect(q,d)
    ones=np.ones(x.shape[:2])
    t=(x,p,q,None,0,q-p,p-x,ones,0.*ones,np.zeros((*ones.shape,2)))
    old=m.bough.batch(t)
    new=m.orchard.batch(t)
    baseline={'Q':q,'V3':q+m.q.boost(x,p,q),'shield':m.shield.batch(t)['shield'],
              'hazel':old['hazel'],'aspen':old['aspen'],'olive':new['olive'],'plum':new['plum']}
    return {**baseline,**predictions}

def aggregate(cases):
    rows=list(cases.items())
    out={}
    for k in NAMES:
        r=[v[k]for _,v in rows]
        w=np.argmax([t['peak']for t in r])
        d=out[k]=dict(worst=rows[w][0],at=r[w]['at'],peak=r[w]['peak'])
        for a in ('rms','detail'):
            d[a]=float(np.mean([t[a]**2 for t in r])**.5)
        d['mae']=float(np.mean([t['mae']for t in r]))
        for a in ('defined','silent','zero','reverse'):
            d[a]=sum(t[a]for t in r)
        d['cos']=sum(t['cosine_sum']for t in r)/d['defined']if d['defined']else None
        d['worse']={a:sum(v[k][a]>v['V3'][a]+1.e-10 for _,v in rows)for a in ('rms','detail','mae')}
    return out

def groups(cases):
    records={'all':cases}
    for k in (*f.ROOTS,*f.RANGES,*f.TEXTURES):
        records[k]={name:r for name,r in cases.items()if k in name.split('/')}
    return {k:aggregate(d)for k,d in records.items()}

def sources():
    return {**l.sources(),**{k:sha(D/k)for k in ('prismfield.py','evidence/prismfield.json','fieldscore.py',
            'test_fieldscore.py','orbitfit.py','evidence/orbitfit.json','rgbprojection.py')}}

def run():
    archive=read('prismfield')
    laws=read('orbitfit')
    m=l.load()
    cases={k:{}for k in CODES}
    for spec,(key,x,p,q,z)in zip(archive['cases'],f.cases(),strict=True):
        assert spec['key']==key
        for tag,u in zip('XPQR',(x,p,q,z)):
            assert not u.flags.writeable and f.fingerprint(u)==spec['frames'][tag]
        row=show(x,p,q,m,laws['laws'])
        assert tuple(row)==NAMES
        # Keep the clean target and Q in the same output format in both comparisons.
        for code in CODES:
            def encode(z):
                v=centre(z)
                return v if code=='continuous'else np.rint(255.*v.astype(np.float16).astype(float))/255.
            target,base=encode(z),encode(q)
            cases[code][key]={n:measure(encode(y),target,base)for n,y in row.items()}
        if len(cases['stored'])%48==0:print(key,flush=True)
    return dict(pins=sources(),names=list(NAMES),selected=laws['selection'],cases=cases,
                groups={k:groups(v) for k,v in cases.items()})

def verify(d):
    assert d['pins']==sources() and d['names']==list(NAMES)
    assert d['selected']==read('orbitfit')['selection']=='fixed/0.25'
    assert tuple(d['cases'])==tuple(d['groups'])==CODES
    for code,cases in d['cases'].items():
        assert list(cases)==[r['key']for r in f.specs()] and len(cases)==192
        assert groups(cases)==d['groups'][code]
        for key,rows in cases.items():
            assert tuple(rows)==NAMES and rows['fixed/0']==rows['rank/0']
            for n,r in rows.items():
                assert r['defined']+r['silent']+r['zero']==56**2 and 0<=r['reverse']<=r['defined']
                assert abs(r['cosine_sum'])<=r['defined']+1.e-8
                assert 0<=r['mae']<=r['rms']+EPS and r['rms']<=r['peak']+EPS
                assert 0.<=r['peak']<=255.+EPS and 0.<=r['detail']<=510.+EPS
                assert all(0<=i<bound for i,bound in zip(r['at'],(56,56,3),strict=True))
    return True

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if '--rerun'in sys.argv:
        data=run()
        assert verify(data)
        write('fieldscore',data)
    assert verify(read('fieldscore'))
