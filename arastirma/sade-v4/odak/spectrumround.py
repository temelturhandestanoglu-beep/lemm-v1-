"""Separate raw, FP16 and RGB8 events on the same V3 mask. No changes to estimators."""
import sys
from collections import defaultdict
import numpy as np
import spectrummodel as model
from summary import D,read,sha,write
import lines

MODES=('raw','half','direct','display','joint')
NAMES=('V3','shield',*model.PLAN)

def sources():
    return {**lines.provenance(D/'spectrummodel.py'),
            **{'odak/'+f:sha(D/f)for f in ('spectrumround.py','spectrumplan.py','spectrumbasis.py',
               'bandbasis.py','echomodel.py','rgbprojection.py','evidence/spectrumfit.json',
               'evidence/lines_spectrum.json')}}

def joint(z):
    # Diagnostic only. As in QUANT, this has no guarantee of respecting the original correction box.
    off=np.rint(z-z[...,1:2])
    g=np.rint((z-off).mean(-1,keepdims=True))
    return np.clip(g,-off.min(-1,keepdims=True),255.-off.max(-1,keepdims=True))+off

def measure(data):
    half=lambda x:(x/255.).astype(np.float16).astype(float)*255.
    enc=(lambda x:x,half,np.rint,lambda x:np.rint(half(x)),joint)
    def peak(z):
        u=z[...,(0,2)]-z[...,1:2]
        return abs(np.diff(u,axis=0)).max(-1).transpose(0,2,3,1).reshape(-1,len(NAMES))
    rows=defaultdict(list)
    for encode in enc:
        clean,hot,cold=[encode(a)for a in data[:3]]
        rows['hue'].append(peak(hot-cold))
        rows['empty'].append(peak(np.concatenate([hot-clean,cold-clean],axis=3)))
    return {k:np.stack(v,0)for k,v in rows.items()}

def record(a):
    raw,half,direct,display,joint=a
    # Fixed mask of stable V3 display values. The alternative encodings are never scored as passes.
    stable=display[:,:1]<1.e-10
    over=(a>1.+1.e-10)&stable
    actual=over[3]
    def count(mask):return np.sum(mask,0).tolist()
    patterns={}
    for n in range(16):
        group=np.all(over[:4]==np.array([(n>>i)&1 for i in range(4)])[:,None,None],0)
        patterns[''.join(str((n>>i)&1)for i in range(4))]=count(group&stable)
    return dict(n=len(raw),stable=int(stable.sum()),cohorts=patterns,
                totals={k:count(m)for k,m in zip(MODES,over,strict=True)},
                changed_by_fp16=count(actual&~over[2]),avoided_by_fp16=count(~actual&over[2]),
                joint_new=count(over[4]&~actual),joint_removed=count(~over[4]&actual),
                raw_at_display=count(actual&over[0]),raw_control_still=count(actual&(raw[:,:1]<1.e-10)))

def run():
    pins=sources()
    f=lines.filament.load(lines.ROOT/'omuz/filament.py')
    h=lines.filament.load(lines.ROOT/'omuz/transverse.py')
    h.f=f
    d=f.load(lines.ROOT/'bagimsiz/directional.py')
    d.q=d.load(lines.ROOT/'koruma/quiet/quiet.py','spectrum_round')
    d.batch=lambda t:{'shield':lines.axis.batch(t)['shield'],**model.batch(t)}
    f.check()
    rows=defaultdict(list)
    def grab(data,*args):
        assert tuple(d.NAMES)==NAMES
        for k,v in measure(data).items():rows[k].append(v)
        return {}
    f.cases=grab
    for op in d.q.MODELS:
        for phase in (0,1):
            grab(f.run(d,op,phase))
            h.run(d,op,phase)
            lines.oblique.run(d,f,op,phase)
            print(op,phase,len(rows['hue']),flush=True)
    assert pins==sources() and all(len(v)==24 for v in rows.values())
    return dict(names=list(NAMES),inputs=pins,modes=list(MODES),
                results={k:record(np.concatenate(v,axis=1))for k,v in rows.items()})

def verify(doc):
    assert doc['inputs']==sources() and doc['names']==list(NAMES) and doc['modes']==list(MODES)
    base=read('lines_spectrum')['groups']['normal']['fp16_rgb8']
    for region in ('hue','empty'):
        row=doc['results'][region]
        ref=base[region]
        for k in ('n','stable'):assert row[k]==ref[k]
        assert row['totals']['display']==ref['new_over1']
        assert row['raw_at_display']==ref['raw_over1_at_new']
        assert row['raw_control_still']==ref['raw_stable_at_new']
        c=row['cohorts']
        np.testing.assert_array_equal(np.sum(list(c.values()),axis=0),[row['stable']]*len(NAMES))
        for i,k in enumerate(MODES[:4]):
            np.testing.assert_array_equal(np.sum([v for m,v in c.items() if m[i]=='1'],axis=0),row['totals'][k])
        for tag,yes,no in [('joint','joint_new','joint_removed'),('direct','avoided_by_fp16','changed_by_fp16')]:
            np.testing.assert_array_equal(np.add(row['totals']['display'],row[yes]),np.add(row['totals'][tag],row[no]))
        print(region,row['totals'],row['changed_by_fp16'],row['avoided_by_fp16'])

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if '--rerun' in sys.argv:
        doc=run()
        verify(doc)
        write('spectrumround',doc)
    else:verify(read('spectrumround'))
