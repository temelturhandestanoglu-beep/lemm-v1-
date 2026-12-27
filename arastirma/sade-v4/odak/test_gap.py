"""Fixed static and temporal invariants for phase-specific single-observation estimates."""
import unittest
import numpy as np
import gapmodel as g
import nullmodel as ref
import gapfit

NAMES = ('zircon', 'opal', 'galena', 'umber')
PARENTS = ('helium', 'horizon', 'helium', 'horizon')


class SingleObservation(unittest.TestCase):
    def setUp(self):
        self.x,self.p,self.q,self.prev = np.random.default_rng(129138).uniform(.1,.9,(4,49,15,3))

    def test_settled(self):
        for slot in (0,1):
            for dtype in (np.float32, np.float64):
                args = [a.astype(dtype) for a in (self.x,self.p,self.q)]
                # Both models receive the same typed controls as the Vulkan comparison.
                controls=dict(slot=slot, age=dtype(0), change=dtype(-1), gap=dtype(0))
                y=g.pic(*args,**controls)
                old=ref.pic(*args,**controls)
                self.assertEqual(tuple(y),NAMES)
                for name,parent in zip(NAMES,PARENTS):
                    np.testing.assert_array_equal(y[name], old[parent])
                    self.assertEqual(y[name].dtype,dtype)

    def test_no_gap(self):
        for slot in (0,1):
            y=g.pic(self.x,self.p,self.q,past=self.prev,slot=slot)
            old=ref.pic(self.x,self.p,self.q,past=self.prev,slot=slot)
            for name,parent in zip(NAMES[:2],PARENTS):
                np.testing.assert_array_equal(y[name],old[parent])
            for name,parent in zip(NAMES[2:],PARENTS):
                self.assertTrue(np.any(y[name]!=old[parent]))

    def test_missing(self):
        for slot,f in enumerate((self.p-self.x,self.q-self.p)):
            y=g.pic(self.x,self.p,self.q,gap=1.,slot=slot,past=self.prev)
            alt=g.pic(self.x,self.p,self.q,gap=1.,slot=slot,past=self.x)
            for n,parent in zip(NAMES,PARENTS):
                w=g.W[slot][parent]
                expected=self.q+gapfit.LIMIT(self.q,gapfit.step(self.x,f,w))
                np.testing.assert_allclose(y[n],expected,atol=1.e-15,rtol=0.)
                np.testing.assert_array_equal(y[n],alt[n])

    def test_isolated_increment(self):
        shift=g.common(self.prev-self.p)
        np.testing.assert_allclose(shift.sum(-1),(self.prev-self.p).sum(-1),rtol=0.,atol=1.e-15)
        np.testing.assert_array_equal(shift[...,0],shift[...,1])
        np.testing.assert_array_equal(shift[...,0],shift[...,2])

    def test_inputs(self):
        trust=self.x[...,1]
        t=self.x,self.p,self.q,None,1,None,self.prev,trust,0.,None
        a,b=g.batch(t),g.batch((*t[:3],np.nan,*t[4:]))
        for n in NAMES:
            np.testing.assert_array_equal(a[n],b[n])
            self.assertTrue(np.isfinite(a[n]).all() and a[n].min()>=0. and a[n].max()<=1.)
