"""Faz bilgisi, karşılaştırmalar, kısıtlı çözüm ve stil ayrımı."""
import os
import sys
import unittest

sys.dont_write_bytecode = True
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import numpy as np
import gapfit as g


class GapFit(unittest.TestCase):
    def setUp(self):
        r = np.random.default_rng(140315)
        self.x = r.uniform(.2,.8,(500,3))
        self.f = r.uniform(-.075,.075,self.x.shape)

    def test_sources(self):
        g.sources()
        self.assertEqual(len(set(g.SITES)),32)
        self.assertTrue(all((2*i+j)%4==0 for i,j in g.SITES))

    def test_observed(self):
        x,f = self.x,self.f
        for slot in (0,1):
            p,q = (x+f,x+f+.03) if slot==0 else (x+.03,x+.03+f)
            a = g.observed(x,p,q,slot)
            b = g.observed(x,p+slot*.02,q+.02,slot)
            np.testing.assert_allclose(a,b,atol=2.e-16,rtol=0.)
            np.testing.assert_allclose(a,f,atol=2.e-16,rtol=0.)
        with self.assertRaises(ValueError):
            g.observed(x,x,x,2)

    def test_light(self):
        x,f = self.x,self.f
        q = g.base(x,f)
        expected = q+g.LIMIT(q,g.light(x,f))
        for slot in (0,1):
            p = q-f if slot else x+f
            for y in g.model.pic(x,p,q,slot=slot,gap=1.,past=x).values():
                np.testing.assert_allclose(y,expected,atol=1.e-14,rtol=0.)

    def test_settled(self):
        x,f = self.x,self.f
        for name,z in g.repeat(x,f).items():
            y = g.model.pic(x,x+f,x+2*f,slot=1,past=None,gap=0.)[name]
            np.testing.assert_array_equal(y,z)

    def test_zero_and_box(self):
        x,f = self.x,np.zeros_like(self.f)
        np.testing.assert_array_equal(g.step(x,f,[1.]*8),f)
        np.testing.assert_array_equal(g.base(x,f),x)
        q = np.array([[0.,.5,1.]])
        np.testing.assert_allclose(g.project(q,1.-q),q)
        t = np.array([[1.,0.,0.]])
        np.testing.assert_allclose(g.project(q,t),[[0.,.5-14./255.,1.]])

    def test_fit_and_exclusion(self):
        x,f = self.x,self.f
        truth = [1./8.,-1./16.,1./64.,-1./64.,1./16.,0.,-1./32.,1./64.]
        y = g.base(x,f)+g.step(x,f,truth)
        gram = g.moments(x,f,dict.fromkeys(g.NAMES,y))
        blocks = dict.fromkeys(g.STYLES,gram)
        w = g.fit(blocks)
        self.assertEqual(w["all"]["helium"]["compact"],truth)
        blocks["natural"] = g.moments(x,f,dict.fromkeys(g.NAMES,g.base(x,f)))
        perturbed = g.fit(blocks)
        self.assertEqual(perturbed["natural"],w["natural"])
        self.assertNotEqual(perturbed["all"],w["all"])


if __name__=="__main__":
    unittest.main()
