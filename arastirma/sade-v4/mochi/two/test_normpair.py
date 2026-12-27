import json
import math
import unittest
import numpy as np
import normpair as m


class PairTests(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(1234)
        self.x=rng.integers(0,256,(7,13,3)).astype(float)
        self.f=rng.integers(-8,9,self.x.shape).astype(float)
        self.s=2*self.f+rng.normal(0,3,self.x.shape)

    def fit(self):
        q=np.zeros((2,5,5))
        m.accumulate(q,m.design(self.x,self.f),self.f,self.s)
        return m.solve(q)

    def test_normal_energy_and_projection(self):
        w,pf=self.fit()
        got=m.predict(self.x,self.f,w)
        for k,(y,z,t) in enumerate(zip(m.components(got['least']),
                                       m.components(got['sphere']),m.components(self.s))):
            self.assertAlmostEqual(np.sum(t*t),np.sum(z*z),places=7)
            self.assertAlmostEqual(np.sum((t-z)**2),pf[k]['sphere_sse'],places=7)
            self.assertAlmostEqual(np.sum((t-y)**2),pf[k]['least_sse'],places=7)
            self.assertGreaterEqual(pf[k]['scale'],1)
        self.assertLessEqual(m.floor_sq(self.f,self.s),np.sum((got['least']-self.s)**2)+1e-9)

    def test_zero_and_rotation(self):
        w,_=self.fit()
        a=m.predict(self.x,self.f,w)
        p=[1,2,0]
        b=m.predict(self.x[...,p],self.f[...,p],w)
        z=m.predict(self.x,np.zeros_like(self.f),w)
        for k in m.NAMES:
            np.testing.assert_array_equal(z[k],0)
            np.testing.assert_allclose(b[k],a[k][...,p],atol=1e-12)

    def test_cone_floor(self):
        f=np.array([[1.,-1.,0],[2,2,2],[0,0,0]])
        target=np.array([[1.,1.,-2],[0,1,2],[3,4,0]])
        self.assertAlmostEqual(m.floor_sq(f,target),6+2+25)
        self.assertEqual(m.floor_sq(f,f*2),0)

    def test_rank_failure(self):
        with self.assertRaises(ValueError):
            m.solve(np.zeros((2,5,5)))

    def test_order_sensitivity(self):
        x=np.zeros_like(self.f)+50
        z=m.phase(x,x,x)
        self.assertEqual(z,dict(raw=0,rgb=0,colour=0))
        a=m.phase(x,x,x+[1,-1,0])
        self.assertEqual(a['rgb'],0)
        self.assertEqual(a['colour'],91)

    def test_clipping_and_opposition(self):
        x=np.full((4,3,3),250.)
        r=m.score(x,x-5,x-5,x*0,x*0+10)
        self.assertEqual((r['clipped'],r['reversed'],r['peak']),(12,12,10))
        self.assertEqual(r['shadow_n'],0)

    def test_record(self):
        doc=json.loads((m.HERE/'normpair.json').read_text())
        ref=m.check_parents()
        self.assertEqual(doc['sources']['normpair.py'],m.sha(m.HERE/'normpair.py'))
        self.assertEqual(set(t['tile'] for t in doc['per_tile']),set(ref))
        self.assertEqual(len(set(doc['training'])),96)
        self.assertTrue(set(doc['training']).isdisjoint(ref))
        self.assertEqual(doc['total']['pixels'],3359232)
        self.assertEqual(len(doc['images']),6)
        for i,side in enumerate(m.SIDES):
            for j,key in enumerate(m.NAMES):
                r=doc['total'][side][key]
                a=[t['a2_rmse'][i][j] for t in doc['per_tile']]
                self.assertAlmostEqual(r['a2_rms'],math.sqrt(np.mean(np.square(a))))
                self.assertGreaterEqual(r['raw_rms'],doc['total'][side]['floor_raw_rms'])
                self.assertAlmostEqual(r['target_rms'],12.77582797,places=7)
                self.assertEqual(r['worse_than_twice'],sum(t['a2_rmse'][i][j]>t['a2_rmse'][i][0]
                                                             for t in doc['per_tile']))


if __name__=='__main__':
    unittest.main()
