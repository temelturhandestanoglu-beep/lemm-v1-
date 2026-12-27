"""İşaretli RGB8 hatasının sönmesini ve tamsayı adım giderini eski kayıtlardan ayır."""
from pathlib import Path
import hashlib,json,os,sys
sys.dont_write_bytecode=True
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[key]='1'
import numpy as np
import centerstats as cs
import weightstats as ws
from summary import D,E,read,sha

PLAN='3baee806d01e1d45fc990d699250438be8d18725aac15fbad580f586ef626e89'
FILES=('surface_orchard','earlycontrast','centerstats','weightstats')
PINS=('3b10b2b959e3ed33f773cce8198dd10b5e0b4a0d4ab3d18e48913f6e90e6ab9c',
      '21005b8d98c3c8400e8c3bcfd7fd96b67c247389a4765729ed2e741a60bc0300',
      '9f92a1fe8827cd31c751659cf4cd1e13b1795f67f36bfd5cb6b7b2c8b3ecfe44',
      '975764538f3e89bee04993193f229eef961f69bdfc94749f42fc38efadf533f2')
METHODS=('V3','aspen','plum','fresh','balance','variance')
SITES=(0,0,0,1,2,3)
LAYOUT=(cs.old.NAMES,cs.ec.METHODS,cs.METHODS,ws.METHODS)
OUT=E/'settlement.json'


def sources():
    text=(D/'SETTLEMENT.md').read_text()
    marker='<!-- ÖN KAYIT SONU -->\n'
    assert text.count(marker)==1
    assert hashlib.sha256(text[:text.index(marker)+len(marker)].encode()).hexdigest()==PLAN
    deps=('settlement.py','test_settlement.py','centerstats.py','earlycontrast.py',
          'weightstats.py','wallcontrast.py','orchardsurface.py','gladesurface.py','boughsurface.py')
    assert tuple(sha(E/(k+'.json'))for k in FILES)==PINS
    return {**{k:sha(D/k)for k in deps},**dict(zip(FILES,PINS,strict=True)),'plan':PLAN}


def chroma(e):
    return e[...,[0,2]]-e[...,1:2]


def peak(v):
    return abs(v).max(-1)


def floor(delta,d):
    q,r=np.divmod(abs(delta),d)
    return (d-r)*q*q+r*(q+1)**2


def line(e,d):
    # Kalan tamsayı e değerini d adımda sıfırla, eşitliği sıfırdan uzağa yuvarla.
    return np.stack([np.sign(e)*((2*j*abs(e)+d)//(2*d))for j in range(d,-1,-1)])


def movements(e,b):
    u,v=e[:-1],e[1:]
    a,c=abs(u),abs(v)
    cross=u*v<0
    down=np.where(cross,a,np.maximum(a-c,0))
    up=np.where(cross,c,np.maximum(c-a,0))
    sq=(v-u)**2
    assert np.array_equal((up+down)**2,sq)
    fixed=(b[1:]==b[:-1]).all(-1)
    static=(e[1:]==e[:-1]).all(-1)
    # Bileşen sayıları. Bir işaret değişikliği ayrı sınıf.
    field=dict(unchanged=u==v,fade=(a>c)&(c>0)&~cross,clear=(a>0)&(c==0),
               appear=(a==0)&(c>0),grow=(c>a)&(a>0)&~cross,flip=cross,
               movement=sq,fade2=np.where((a>c)&~cross,sq,0),release2=down**2,
               depart2=up**2,flip2=2*down*up,down=down,up=up)
    metrics={k:data.sum(-1)for k,data in field.items()}
    metrics.update(fixed=fixed,rgb1=fixed&(peak(v-u)>1),color1=fixed&(peak(chroma(v-u))>1),
                   heldColor1=fixed&static&(peak(chroma(v))>1),
                   fixed2=fixed*metrics['movement'])
    return metrics


def aggregate(values,mask=None):
    return {k:(v if mask is None else v*mask).sum(1).tolist()for k,v in values.items()}


def history(e,b):
    hit=peak(e)>0
    frozen=(b==b[:1]).all((0,2))
    # Tam eşleşmenin ardından hata geri gelir mi? İlk görünen hatayı geri dönüş sayma.
    seen=np.maximum.accumulate(hit,axis=0)
    returned=(seen[:-1]&~hit[:-1]&hit[1:]).any(0)
    end=hit[-1]
    color=peak(chroma(e[-1]))>1
    def group(m):
        count=lambda v:int((m&v).sum())
        return dict(n=int(m.sum()),first=count(hit[0]),ever=count(hit.any(0)),
            erased=count(hit[0]&(~hit[1:]).any(0)),returned=count(returned),
            end=count(end),endRgb1=count(peak(e[-1])>1),endColor1=count(color),
            lastingColor1=count((peak(chroma(e))>1).all(0)),
            monotoneClear=count((np.diff(abs(e),axis=0)<=0).all((0,2))&
                    (e[1:]*e[:-1]>=0).all((0,2))&hit[0]&~end))
    return dict(all=group(np.ones_like(frozen)),frozen=group(frozen),varying=group(~frozen))


def scenarios(e,b):
    out=[]
    zero=(e[-1]==0).all(1)
    real=((e[1:]-e[:-1])**2).sum(-1)
    trail=abs(e).sum(-1)
    for i in range(5):
        x=e[i]
        d=5-i
        path=line(x,d)
        cost=(np.diff(path,axis=0)**2).sum(-1)
        least=floor(x,d).sum(-1)
        assert np.array_equal(cost.sum(0),least)
        clipped=path+b[i:]
        bad=((clipped<0)|(clipped>255)).any((0,2))
        actual=real[i:].sum(0)
        fixed=floor(e[-1]-x,d).sum(-1)
        immediate=(x*x).sum(-1)
        assert (actual>=fixed).all()and (least<=immediate).all()
        total=lambda a:int(a.sum())
        data=dict(actual=actual,immediate=immediate,linear=least,endpoint=fixed,
                  actualTrail=trail[i+1:].sum(0),linearTrail=abs(path[1:]).sum((0,2)))
        def summary(mask):
            return dict(n=total(mask),**{k:total(z[mask])for k,z in data.items()})
        out.append(dict(start=i+1,all=summary(np.ones(len(x),bool)),endZero=summary(zero),
                        outOfRange=total(bad),above=total(actual>least),below=total(actual<least),
                        linearByStep=cost.sum(1).tolist(),linearByAge=abs(path[1:]).sum((1,2)).tolist()))
    return out


def witnesses(xyz,masks,e,b,steps):
    def point(score):
        t,j=np.unravel_index(score.argmax(),score.shape)
        if not score[t,j]:return None
        x,y,start=map(int,xyz[j])
        return dict(x=x,y=y,frame=start+int(t)+1,age=int(t)+2,value=int(score[t,j]),
                    states=''.join(next(k for k,m in masks.items()if m[i,j])for i in range(6)),
                    signed=e[:,j].tolist(),reference=b[:,j].tolist())
    return dict(maxStep=point(steps['movement']),maxFade=point(steps['fade2']),
                maxFlip=point(steps['flip2']),maxFixedColor=point(steps['fixed']*peak(chroma(np.diff(e,axis=0)))))


def measure(xyz,masks,pixels):
    y,b=pixels.astype(np.int32)
    e=y-b
    ages=dict(absolute=abs(e).sum(-1),squared=(e*e).sum(-1),
              chroma=(chroma(e)**2).sum(-1),residual=peak(e)>0,color1=peak(chroma(e))>1)
    steps=movements(e,b)
    phases={}
    for a,m in masks.items():
        for k,n in masks.items():
            part=m[:-1]&n[1:]
            if part.any():phases[a+k]=aggregate(steps,part)
    return dict(sha=cs.wc.digest(pixels),ages=aggregate(ages),signed=e.sum(1).tolist(),
                levels={k:aggregate(ages,m)for k,m in masks.items()},steps=aggregate(steps),
                paths=phases,history=history(e,b),scenarios=scenarios(e,b),
                witnesses=witnesses(xyz,masks,e,b,steps))


def collect(paths):
    pins=sources()
    docs=[read(k)for k in FILES]
    assert len(paths)==len(set(paths))==4
    def check():
        for root,doc in zip(paths,docs,strict=True):
            cs.wc.check_files(root,doc['capture'])
    check()
    out=dict(sources=pins,trace={k:{n:f['trace']for n,f in doc['capture']['files'].items()}
              for k,doc in zip(FILES,docs,strict=True)},records={})
    for net in cs.NETS:
        raw=[p/(net+'.bin')for p in paths]
        blocks=[cs.old.blocks(raw[0]),*(cs.wc.unpack(np.fromfile(p,np.uint8))for p in raw[1:])]
        for group in zip(*blocks,strict=True):
            case=group[0][0]
            assert all(k==case for k,_ in group)
            tag=net+'/'+case
            blocks4=[v for _,v in group]
            for block in blocks4[1:]:np.testing.assert_array_equal(block[0],blocks4[0][4])
            xyz=cs.old.coordinates(case)
            flags,_,_,wall=cs.old.planes(blocks4[0][-1],xyz)
            _,_,masks=cs.ec.groups(flags,wall)
            row=out['records'][tag]=dict(n=len(xyz),marker=cs.wc.digest(blocks4[0][-1]),
                                         coordinates=cs.wc.digest(xyz.astype('<i4')),methods={})
            for name,site in zip(METHODS,SITES,strict=True):
                pixels=blocks4[site][LAYOUT[site].index(name)]
                assert cs.wc.digest(pixels)==docs[site]['records'][tag]['sha'][name]
                if site:np.testing.assert_array_equal(pixels[1],blocks4[0][4,1])
                row['methods'][name]=measure(xyz,masks,pixels)
            print(tag,[sum(m['steps']['fade2'])for m in row['methods'].values()],flush=True)
    check()
    assert sources()==pins
    return out


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    if len(sys.argv)!=5:raise SystemExit('Orchard, Early, Center ve Weight dizinleri gerekli')
    doc=collect([Path(p).resolve()for p in sys.argv[1:]])
    from test_settlement import verify
    verify(doc)
    OUT.write_text(json.dumps(doc,separators=(',',':'),allow_nan=False)+'\n')
    print(sha(OUT))
