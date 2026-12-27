import unittest
import numpy as np
import jointmodel
import tonalmodel as model
from tonalbound import projection
from summary import read


class Tonal(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(798550)
        self.x = rng.random((18,19,3))
        self.p = np.clip(self.x+rng.normal(0,.017,self.x.shape),0.,1.)
        self.q = np.clip(self.p+rng.normal(0,.017,self.x.shape),0.,1.)

    def test_order_and_hold(self):
        for x in (self.x,np.zeros_like(self.x),np.ones_like(self.x)):
            out = model.pic(x,x,x)
            self.assertEqual(tuple(out),('timbre','ochre','vellum','agate'))
            for y in out.values():np.testing.assert_array_equal(x,y)

    def test_fixed_lower_lights(self):
        x = self.x*.09
        args = x,self.p,self.q
        for s in (0,1):
            kw = dict(past=self.p,change=.15,age=.05,gap=.04,slot=s)
            np.testing.assert_array_equal(model.pic(*args,**kw)['vellum'],
                                          jointmodel.pic(*args,**kw)['relief'])

    def test_anchor_at_zero(self):
        args = self.x,self.p,self.x
        np.testing.assert_array_equal(model.pic(*args)['agate'],jointmodel.pic(*args)['relief'])

    def test_missing_base(self):
        for slot in (0,1):
            t = (self.x,self.p,self.q,None,slot,None,self.x,.3,.15,None)
            a = model.batch(t)
            b = model.batch((*t[:3],-self.p,*t[4:]))
            for k,y in a.items():
                self.assertTrue(np.all((y>=0.)&(y<=1.)))
                np.testing.assert_array_equal(y,b[k])

    def test_limits(self):
        for key in ('tonalfit','tonalanchor'):
            spec = read(key)
            self.assertEqual(spec['requirements'],[7.46,14.03,1.94])
            for rows in spec['runs'].values():
                r = rows[-1] if isinstance(rows,list) else rows['attempts'][-1]
                self.assertTrue(r['passed'])
                for k in ('raw','final'):
                    n,x,q,_ = r[k]
                    self.assertTrue(n<=7.46 and x>=14.03 and q>=1.94)
                self.assertTrue(all((w*8192).is_integer() for w in r['weights']))

    def test_projection(self):
        matrix = np.array(read('tonalmoments')['matrices'])[:,0].mean(0)
        for case in read('tonalbound')['results'].values():
            for r in case.values():
                v = projection(matrix,r['indices'],r['limits'])
                self.assertLess(abs(v['dual']-r['N3']**2),1.e-8)
