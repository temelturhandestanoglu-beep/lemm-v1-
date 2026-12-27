"""Support-aware development comparison for missing, not trusted, second responses."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
from summary import D,sha,read,write
import phaseveilscore as metrics
import curvature25 as exp
import wallcontrast as wc
import orchardsurface as a

NAMES=('V3','aspen','plum','variance','cadence','witness',*exp.NAMES[1:])


def mask(flags):
    n,_,gap0,valid,_,slot=np.moveaxis(flags,-1,0)
    return n&~gap0&~valid&~slot


def delta(gate,ref,pair):
    moved=(pair[0]!=ref[0]).any(-1)
    assert np.array_equal(ref[1],pair[1])
    assert not (moved&~gate).any()
    return dict(changes=moved.sum(1).tolist(),outside=0,bare=0)


def sources():
    return {**exp.sources(),**metrics.sources(),**{k:sha(D/k)for k in
            ('curvstats.py','test_curvstats.py','evidence/weightstats.json','evidence/phaseobs.json')}}


def collect(old,weight,reach,work):
    prior=read('surface_orchard')
    base=read('weightstats')
    best=read('reach25stats')
    new=json.loads((work/'record.json').read_text())
    archive=[(old,prior['capture']),(weight,base['capture']),(reach,best['capture']),(work,new)]
    for directory,rec in archive:wc.check_files(directory,rec)
    assert new['sources']==exp.sources() and new['host']==sha(work/'surface')
    assert (work/'surface.cpp').read_text()==exp.harness((old/'surface.cpp').read_text())
    for name,text in exp.laws((old/'plum/v.comp').read_text()).items():
        assert (work/name/'v.comp').read_text()==text
    doc=dict(sources=sources(),strength=3.,frames=768,capture=new,records={})
    for net in exp.NETS:
        fn=net+'.bin'
        lines=(work/(net+'.txt')).read_text().splitlines()
        assert lines[0]==a.DEVICE and lines[-1]=='ADONE 384 frames 4 scenes 0 locked'
        assert not any('ERROR'in line for line in lines)
        assert len([s for s in lines if s.startswith(a.TAGS)])==48
        def data(p):return wc.unpack(np.fromfile(p/fn,np.uint8))
        for (key,ref),(key2,v),(key3,w),(key4,f)in zip(a.blocks(old/fn),data(weight),data(reach),data(work),strict=True):
            assert key==key2==key3==key4
            tag=net+'/'+key
            xyz=a.coordinates(key)
            flags=a.planes(ref[-1],xyz)[0]
            gate=mask(flags[0])
            assert not mask(flags[1]).any()
            assert np.array_equal(f[0],ref[a.NAMES.index('plum')])
            pixels=dict(zip(NAMES,(ref[0],ref[a.NAMES.index('aspen')],f[0],v[-1],w[1],w[-1],*f[1:]),strict=True))
            differences={k:delta(gate,w[-1],pixels[k])for k in exp.NAMES[1:]}
            row=metrics.analyse(xyz,pixels)
            row.update(changed=differences,support=gate.sum(1).tolist())
            doc['records'][tag]=row
            print(tag,row['support'],{k:round(row['means'][k]['temporal'],5)for k in NAMES},flush=True)
    for directory,rec in archive:wc.check_files(directory,rec)
    return doc


def verify(d):
    assert d['sources']==sources()and d['capture']['sources']==exp.sources()
    assert d['frames']==768 and d['strength']==3. and d['capture']['device']==a.DEVICE
    other=read('weightstats')['records']
    best=read('reach25stats')['records']
    assert tuple(d['records'])==tuple(best)
    for k,r in d['records'].items():
        assert tuple(r['means'])==NAMES and r['n']==best[k]['n']
        assert len(r['support'])==6
        for m in NAMES:
            sums=r['scores'][m]['all']
            assert r['means'][m]==metrics.means(sums,r['n'])
            for field,v in sums.items():
                assert all(isinstance(x,int) and x>=0 for x in v)
            if m in exp.NAMES[1:]:
                q=r['changed'][m]
                assert q['bare']==q['outside']==0
                assert all(0<=x<=g<=r['n'] for x,g in zip(q['changes'],r['support'],strict=True))
                assert bool(sum(q['changes']))==(r['sha'][m]!=r['sha']['witness'])
            else:
                old=(other if m=='variance'else best)[k]
                assert r['sha'][m]==old['sha'][m]
                assert sums==old['scores'][m]['all']
    return True


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)==5:
        d=collect(*map(Path,sys.argv[1:]))
        assert verify(d)
        write('curvstats',d)
    elif len(sys.argv)>1:raise SystemExit('Orchard, Weight, Reach, Curvature required')
    assert verify(read('curvstats'))
