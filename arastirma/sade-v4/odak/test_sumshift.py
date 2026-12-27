"""Eski denetimlerle birlikte renk artışı, hareket ve RGB sınırlarını sına."""
import unittest
import sumshift as s
import numpy as np


def verify(doc):
    prior=s.read('groveprobe')
    s.control.check(prior)
    assert doc['inputs']==s.sources() and doc['names']==list(s.NAMES)
    assert doc['alpha']==s.ALPHA==1.1220703125 and doc['epsilon']==s.EPS==1.e-10
    for key in ('bank_sha256','centres','seed','strength','reference'):
        assert doc[key]==prior[key]
    assert doc['control_fields']==s.check_controls(doc)>0
    data=doc['ordinary']
    assert tuple(data['results'])==tuple(s.bank.CASES)
    assert tuple(data['phases'])==tuple(map(str,s.probe.LEVELS))
    assert set(data['ramps'])=={'0','1'}
    for k in data['ramps']:
        assert tuple(data['ramps'][k])==tuple(map(str,s.probe.LEVELS[1:]))
    def totals(parts,level,n=s.bank.N*6):
        s.control.check_partial(parts,n)
        assert parts['all']['half_over']==np.add(parts['dark']['half_over'],parts['rest']['half_over']).tolist()
        assert parts['all']['half_peak']==np.maximum(parts['dark']['half_peak'],parts['rest']['half_peak']).tolist()
        for row in parts.values():
            for name,k in (('raw','raw_over'),('half','half_over'),('rgb8','new')):
                events=np.array(row[k])
                assert events.shape==(6,) and np.all((0<=events)&(events<=row['stable']))
                add,remove=(np.array(row['vs_larch'][name][p])for p in ('added','removed'))
                assert add.shape==remove.shape==(6,)
                assert np.all((add>=0)&(add<=events)) and np.all((remove>=0)&(remove<=events[s.LARCH]))
                assert add[s.LARCH]==remove[s.LARCH]==0
                np.testing.assert_array_equal(events-events[s.LARCH],add-remove)
                if level==100:
                    assert (add[3:]==0).all() and (remove[3:]==0).all()
                if level==0:
                    for v in (events,add,remove):
                        assert v[4]==v[5]
            for j,count in enumerate(row['half_over']):
                assert (count>0)==(row['half_peak'][j]>1.+s.EPS)
    for levels in data['results'].values():
        assert tuple(levels)==tuple(map(str,s.LEVELS))
        assert levels['100']['0']==levels['100']['1']
        for level,slots in levels.items():
            assert set(slots)=={'0','1'}
            for groups in slots.values():
                totals(groups,int(level))
    for key,level in (('single',0),('half_trust',50)):
        group=doc[key]
        assert set(group)=={'0','1','phase_change','phase_all'}
        for slot in ('0','1'):
            totals(group[slot],level)
        totals(group['phase_change'],level,s.bank.N)
        assert group['phase_all']['n']==s.bank.N
    return True


class TestShift(unittest.TestCase):
    def test_scaling(self):
        x=np.array([[.31,.5,.7],[.4,.2,.45]])
        f=np.array([[.005,-.01,.015],[.02,.01,-.02]])
        colour=lambda z:z-s.model.avg(z)
        for gap in (0.,.25,.5,.75,1.):
            q=x+(2.-.4*gap)*f
            ext=s.increment(x,q,gap)
            np.testing.assert_allclose(s.model.avg(ext),0.,atol=1.e-16,rtol=0.)
            np.testing.assert_allclose(s.ALPHA*colour(q-x)+ext,2.*s.ALPHA*colour(f),atol=1.e-15,rtol=0.)
            np.testing.assert_allclose(s.ALPHA*colour(q-x)+gap*ext,
                                       s.ALPHA*(2.-.4*gap*(1.-gap))*colour(f),atol=1.e-15,rtol=0.)

    def test_history_and_bounds(self):
        rng=np.random.default_rng(27411)
        x=rng.uniform(.05,.95,(160,3))
        p=np.clip(x+rng.uniform(-.07,.07,x.shape),0.,1.)
        q=np.clip(p+rng.uniform(-.07,.07,x.shape),0.,1.)
        q[:2]=[0.,1.,0.],[0.,1.,1.]
        for slot in (0,1):
            opts=dict(slot=slot,past=rng.uniform(-.1,.1,x.shape),gap=.5,
                      usable=True,age=.15,change=.025)
            observed=s.pic(x,p,q,**opts)
            orig=s.model.pic(x,p,q,**opts)
            inert=s.pic(x,p,q,**{**opts,'usable':False})
            lo,hi=s.model.ops['bounds'](q)
            for name,result in observed.items():
                if name in orig:
                    np.testing.assert_array_equal(result,orig[name])
                assert np.all(result>=q+lo) and np.all(result<=q+hi)
                assert abs(result-inert[name]).max()>.0001
            same=s.pic(x,x,x,**opts)
            for z in same.values():
                np.testing.assert_array_equal(z,x)

    def test_consistency(self):
        sample=s.bank.samples()[:512].astype(float)/1020.
        x,p,q=sample[:,:,1,1].transpose(1,0,2)
        for slot,f0 in enumerate((p-x,q-p)):
            for level,k in ((50,.8),(0,.6)):
                for move in s.bank.MOVES[0,:,0]/4.:
                    f=f0+move/255.
                    out=s.fill(sample,slot,level,move)
                    np.testing.assert_array_equal(out[:,0],sample[:,0])
                    np.testing.assert_array_equal(out[:,1,1,1],np.clip(x+(k if slot else 1.)*f,0.,1.))
                    np.testing.assert_allclose(out[:,2,1,1],np.clip(x+(1.+k)*f,0.,1.),atol=1.e-15,rtol=0.)

    def test_positions(self):
        # Her yöntem için bildirilen en büyük RGB8 adımını yerinden yeniden hesapla.
        data=s.read('sumshift')
        bank=s.bank.samples().astype(float)/1020.
        def repeat(name,level,slot,row):
            idx,channel,sign=np.array(row['worst']).T
            ref=bank[idx]
            x,p,q=ref[:,:,1,1].transpose(1,0,2)
            past=(p-x,q-p)
            move=np.eye(3)[channel]*sign[:,None]
            if name=='F':
                a=s.fill(ref,slot,level)
                b=s.fill(ref,slot,level,move)
            else:
                a,b=ref,ref.copy()
                diff=np.array(s.bank.CASES[name])[None,:,None]*move[:,None,:]
                b[:,1:,1,1]=(a[:,1:,1,1]*1020.+4.*diff)/1020.
            y,z=(s.evaluate(t,past,slot,level)for t in (a,b))
            stable,_,raw,rgb,half=s.measure(s.old.v3(a),s.old.v3(b),y,z)
            assert stable.all()
            np.testing.assert_array_equal(np.diagonal(rgb),row['rounded_peak'])
            assert np.all(np.diagonal(raw)<=np.array(row['raw_peak'])+s.EPS)
            assert np.all(np.diagonal(half)<=np.array(row['half_peak'])+s.EPS)
        for tag,levels in data['ordinary']['results'].items():
            for level,phases in levels.items():
                for slot,rows in phases.items():
                    repeat(tag,int(level),int(slot),rows['all'])
        for section,level in (('single',0),('half_trust',50)):
            for slot in (0,1):
                repeat('F',level,slot,data[section][str(slot)]['all'])

    def test_report(self):
        self.assertTrue(verify(s.read('sumshift')))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimleri etkinleştir')
    unittest.main()
