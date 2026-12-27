"""3,00 · X ve Q'dan renk genliğini kestirme. Yalnız FP64 işlemci tanısı."""
from types import FunctionType
import groveprobe as control
import numpy as np
from summary import D,read,write,sha

probe=control.original
old=probe.old
bank=probe.bank
model=control.model
ALPHA=1.+model.W[16][-1]
NAMES=(*model.PLAN,'full','weighted')
LARCH=NAMES.index('larch')
LEVELS=(100,50,0)
PIN='c02985a6c01f2043b89c3c15f86757cd331f82d8566c458ef4075fe80b419e2d'
EPS=1.e-10


def sources():
    files=('sumshift.py','test_gapprobe.py','evidence/groveprobe.json')
    hashes={**control.sources(),**{f:sha(D/f) for f in files}}
    assert hashes['evidence/groveprobe.json']==PIN
    assert read('groveprobe')['inputs']==control.sources()
    return hashes


def increment(x,q,gap):
    s=q-x
    return ALPHA*(2./(2.-.4*gap)-1.)*(s-model.avg(s))


def pic(x,p,q,**opts):
    # Aynı işlemleri aynı sırada tut. Koruma öncesi istekleri yerel
    # işlev kapsamında kaydet. grovemodel'in ad alanına yazılmaz.
    captured=[]
    protect=model.ops['protect']
    def capture(q,d):
        captured.append(d)
        return protect(q,d)
    env=dict(vars(model),ops=dict(model.ops,protect=capture))
    call=FunctionType(model.pic.__code__,env,model.pic.__name__)
    call.__kwdefaults__=model.pic.__kwdefaults__
    result=call(x,p,q,**opts)
    assert tuple(result)==NAMES[:4] and len(captured)==4
    gap=opts['gap']
    d=captured[LARCH]
    add=increment(x,q,gap)
    for key,z in (('full',add),('weighted',gap*add)):
        result[key]=q+protect(q,d+z)
    return result


def evaluate(patches,past,slot,level):
    x,p,q=patches[:,:,1,1].transpose(1,0,2)
    assert np.all((q>=0.)&(q<=1.))
    out=pic(x,p,q,slot=slot,past=past[slot],age=0.,gap=1.-level/100.,
            usable=level==100,change=0. if level==100 else -1.)
    if level==100:
        for key in ('alder','full','weighted'):
            np.testing.assert_array_equal(out['larch'],out[key])
    if not level:
        np.testing.assert_array_equal(out['full'],out['weighted'])
    z=np.stack(list(out.values()),axis=1)
    assert tuple(out)==NAMES and z.dtype==np.float64
    assert np.isfinite(z).all() and z.min()>=0. and z.max()<=1.
    return z


def measure(first,other,a,b):
    half=lambda z:255.*z.astype(np.float16).astype(float)
    return (*old.measure(first,other,a,b),old.delta(half(a),half(b)))


def tally(parts,dark):
    groups=old.tally([part[:4] for part in parts],dark)
    stable,_,raw,rgb,half=[np.concatenate(v)for v in zip(*parts)]
    for key,select in (('all',stable),('dark',stable&dark),('rest',stable&~dark)):
        row=groups[key]
        a,b,h=raw[select],rgb[select],half[select]
        row['half_over']=(h>1.+EPS).sum(0).tolist()
        row['half_peak']=h.max(0).tolist()
        row['vs_larch']={}
        for name,mask in (('raw',a>1.+EPS),('half',h>1.+EPS),('rgb8',b>1)):
            ref=mask[:,LARCH:LARCH+1]
            row['vs_larch'][name]=dict(added=(mask&~ref).sum(0).tolist(),
                                        removed=(~mask&ref).sum(0).tolist())
    return groups


def compare_legacy(result,previous):
    # Denetim satırlarının tüm sayımları, tepeleri ve konumları.
    if isinstance(previous,dict):
        return sum(compare_legacy(result[k],v)for k,v in previous.items())
    if isinstance(previous,list):
        assert len(previous)==6 and result[:4]==previous[2:],(result,previous)
        return 4
    assert result==previous,(result,previous)
    return 1


def check_controls(doc):
    prev=read('groveprobe')
    assert prev['names'][2:]==doc['names'][:4]
    count=0
    for tag,levels in doc['ordinary']['results'].items():
        for level,phases in levels.items():
            count+=compare_legacy(phases,prev['ordinary']['results'][tag][level])
    for field in ('phases','ramps'):
        count+=compare_legacy(doc['ordinary'][field],prev['ordinary'][field])
    count+=compare_legacy(doc['single'],prev['single'])
    return count


def ordinary(patches,past,dark):
    base={(s,l):evaluate(patches,past,s,l)for s in (0,1)for l in probe.LEVELS}
    first=old.v3(patches)
    phases={str(l):probe.step(base[0,l],base[1,l])for l in probe.LEVELS}
    ramps={str(s):{str(l):probe.step(base[s,l+25],base[s,l])for l in probe.LEVELS[1:]}for s in (0,1)}
    data={}
    for tag,moves in zip(bank.CASES,bank.MOVES,strict=True):
        chunks={(s,l):[]for s in (0,1)for l in LEVELS}
        for move in moves:
            changed=patches.copy()
            changed[:,1:,1,1]=(patches[:,1:,1,1]*1020.+move)/1020.
            test={k:evaluate(changed,past,*k)for k in chunks}
            other=old.v3(changed)
            for key,value in test.items():
                chunks[key].append(measure(first,other,base[key],value))
        entries=data[tag]={}
        for (s,l),parts in chunks.items():
            entries.setdefault(str(l),{})[str(s)]=tally(parts,dark)
        assert entries['100']['0']==entries['100']['1']
        print(tag,entries['50']['0']['all']['new'],entries['50']['1']['all']['new'],flush=True)
    return dict(results=data,phases=phases,ramps=ramps)


def fill(patches,slot,level,move=None):
    if level==0:
        return probe.single(patches,slot,move)
    assert level==50
    x,p,q=patches[:,:,1,1].transpose(1,0,2)
    f=q-p if slot else p-x
    if move is not None:
        f=f+move/255.
    y=np.clip(x+(.8 if slot else 1.)*f,0.,1.)
    z=np.clip(y+(1. if slot else .8)*f,0.,1.)
    np.testing.assert_allclose(z,np.clip(x+1.8*f,0.,1.),rtol=0.,atol=1.e-15)
    out=patches.copy()
    out[:,1,1,1]=y
    out[:,2,1,1]=z
    return out


def coherent(patches,past,dark,level):
    entries={}
    phases=[]
    for s in (0,1):
        sample=fill(patches,s,level)
        base=evaluate(sample,past,s,level)
        first=old.v3(sample)
        phases.append((first,base))
        parts=[]
        for move in bank.MOVES[0,:,0]/4.:
            changed=fill(patches,s,level,move)
            test=evaluate(changed,past,s,level)
            parts.append(measure(first,old.v3(changed),base,test))
        entries[str(s)]=tally(parts,dark)
        print('F',level,s,entries[str(s)]['all']['new'],flush=True)
    (ref0,y0),(ref1,y1)=phases
    entries['phase_change']=tally([measure(ref0,ref1,y0,y1)],dark[:bank.N])
    entries['phase_all']=probe.step(y0,y1)
    return entries


def run():
    pins=sources()
    patches=bank.samples()
    assert bank.digest(patches)==bank.PIN
    patches=patches.astype(float)/1020.
    x,p,q=patches[:,:,1,1].transpose(1,0,2)
    past=(p-x,q-p)
    dark=np.tile((x@[.25,.5,.25])<=.105,6)
    doc=dict(inputs=pins,names=list(NAMES),alpha=ALPHA,bank_sha256=bank.PIN,centres=bank.N,
             seed=bank.SEED,strength=3.,reference='V3',numpy=np.__version__,epsilon=EPS,
             ordinary=ordinary(patches,past,dark),single=coherent(patches,past,dark,0),
             half_trust=coherent(patches,past,dark,50))
    doc['control_fields']=check_controls(doc)
    assert sources()==pins
    return doc


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimleri etkinleştir')
    write('sumshift',run())
