"""Renk yönü, kutu, sınırlar ve eski kayıt için denetimler."""
import unittest
import wedgefit as w
import numpy as np


def verify(doc):
    assert doc['phase']==0 and doc['tiles']==96 and doc['pixels']==96*108**2
    assert doc['sources']==w.pins() and doc['epsilon']==1.e-9
    assert doc['sites']==[list(t)for t in w.cal.SITES] and doc['styles']==list(w.cal.STYLES)
    assert doc['terms']==w.c.groveplan.ACTIVE and doc['knots']==[3.,9.,24.,56.]
    assert doc['columns']==['N1','X','Q','N3'] and tuple(doc['stages'])==w.STAGES
    assert list(doc['results'])==[f'{m}/{l}' for m in w.METHODS for l in w.LEVELS]
    old=w.read('crownfit')
    for name,exp in doc['results'].items():
        method,level=name.split('/')
        target=np.array([float(level),14.03,1.94])
        lim=target.copy()
        gram=np.array(exp['gram'])
        assert gram.shape==(25,25) and len(exp['history']) in range(1,13)
        prior=old['experiments']['peak/'+level]
        if method=='peak':
            np.testing.assert_allclose(gram,prior['gram'],rtol=0.,atol=1.e-10)
            assert len(exp['history'])==len(prior['history'])
        for i,t in enumerate(exp['history']):
            last=i+1==len(exp['history'])
            assert (w.c.fit.SIGN*(lim-target)>=0.).all()
            try:rec=w.c.cone(gram,lim)
            except ValueError as e:
                assert last and t==dict(error=str(e),limits=lim.tolist(),passed=False)
                break
            for k in rec:assert rec[k]==t[k]
            z=np.rint(8192.*np.array(t['full']))/8192.
            assert z[16:].min()>=0. and z.tolist()==t['weights']
            raw=z@gram[:21,:21]@z
            r=np.sqrt([raw-2*z@gram[:21,k]+gram[k,k] for k in (-4,-2)]+[raw,raw-2*z@gram[:21,-3]+gram[-3,-3]])
            np.testing.assert_allclose(w.pool(t['measures']['raw']),r,rtol=0.,atol=1.e-9)
            slack=w.margin(t['measures'],target[None,:])[0]
            assert slack.tolist()==t['slack'] and t['passed']==bool(slack.min()>=0.)
            assert not t['passed'] or last
            if method=='peak':
                prev=prior['history'][i]
                assert prev['weights']==t['weights']
                for k in w.STAGES:np.testing.assert_allclose(prev['measures'][k],t['measures'][k],rtol=0.,atol=1.e-11)
            lim=w.tighten(lim,slack)
        final=exp['history'][-1]
        assert final['passed'] or 'error' in final or len(exp['history'])==12
        for attempt in exp['history']:
            if 'error'in attempt:continue
            assert len(attempt['diagnostics'])==3
            for i,d in enumerate(attempt['diagnostics']):
                old_diag=prior['history'][-1]['diag'][i]
                assert d['exact']==old_diag['exact']
                assert tuple(d['stages'])==w.STAGES
                for row in [*d['stages'].values(),d['original_box']]:
                    assert 0<=row['loss_exact']<=min(d['exact'],row['loss'])<=373248
                    assert (row['loss_exact']>0)==(row['peak_exact']>w.EPS)
                    for k in ('q','u'):
                        assert (row['negative_'+k]>0)==(row['min_'+k]<-w.EPS)
                if method=='peak':
                    r=d['stages']['projected']
                    assert r==d['original_box']
                    if attempt['passed']:
                        assert r['loss']==old_diag['reduced'] and r['loss_exact']==old_diag['lost_exact']
                else:
                    assert 0<=d['blocked']<=d['scaled']<=373248
                    for k in ('raw','projected'):
                        row=d['stages'][k]
                        assert row['loss']==row['negative_q']==row['negative_u']==0
    return True


class Wedge(unittest.TestCase):
    def test_projections(self):
        g=np.random.default_rng(39147)
        x,q=g.random((2,4096,3))
        q[:64]=.5
        x[64:128]=q[64:128]
        x[128:192]=.5+.5*q[128:192]
        q[192:256]=.5+.5*x[192:256]
        base=w.c.sg.centre(q-x)
        t,v=w.opp(q),w.opp(q-x)
        a,b=[w.direction(x,q,k)for k in ('opp','rgb')]
        for d in (a,b):
            assert np.max(abs(d.mean(1)))<1.e-14
            for ref in (t,v):assert w.dot(w.opp(d),ref).min()>=-1.e-14
            ok=w.dot(t,v)>=0.
            np.testing.assert_allclose(d[ok],base[ok],atol=1.e-14,rtol=0.)
        assert np.all(w.dot(b-base,b-base)<=w.dot(a-base,a-base)+1.e-13)
        assert np.all(w.dot(w.opp(a)-v,w.opp(a)-v)<=w.dot(w.opp(b)-v,w.opp(b)-v)+1.e-13)

    def test_box(self):
        g=np.random.default_rng(117)
        q=g.random((8192,3))
        q[:6]=np.r_[np.eye(3),1.-np.eye(3)]
        h=w.c.sg.centre(g.random(q.shape)-q)
        common=g.normal(size=len(q))
        lo,hi=w.rgb.bounds(q)
        d,r=w.box(common,h,lo,hi)
        assert np.all((d>=lo)&(d<=hi)) and np.all((r>=0.)&(r<=1.))
        np.testing.assert_allclose(w.opp(d),w.opp(h)*r[:,None],atol=1.e-14,rtol=0.)
        s=(r+1.e-7)[:,None]*h
        bad=r<1.
        assert np.all((lo-s).max(1)[bad]>(hi-s).min(1)[bad])
        np.testing.assert_array_equal(r[:6],0.)

    def test_joint_box(self):
        g=np.random.default_rng(843)
        q=g.random((1024,3))
        h=w.c.sg.centre(g.normal(size=q.shape))*.04
        common=g.normal(size=len(q))*.05
        lo,hi=w.rgb.bounds(q)
        d,r=w.joint_box(common,h,lo,hi)
        assert np.all((d>=lo)&(d<=hi)) and np.all((r>=0.)&(r<=1.))
        np.testing.assert_allclose(w.opp(d),w.opp(h)*r[:,None],atol=1.e-14,rtol=0.)
        # Sık ızgarada en az bir daha iyi çift bulunursa çözüm yanlış.
        _,cap=w.box(common,h,lo,hi)
        target=common[:,None]+h
        cost=w.dot(d-target,d-target)
        for v in np.linspace(0.,1.,257):
            hue=(cap*v)[:,None]*h
            y=hue+np.clip(common,(lo-hue).max(1),(hi-hue).min(1))[:,None]
            assert (cost<=w.dot(y-target,y-target)+1.e-14).all()

    def test_archive(self):
        self.assertTrue(verify(w.read('wedgefit')))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Denetimler etkin olmalı')
    unittest.main()
