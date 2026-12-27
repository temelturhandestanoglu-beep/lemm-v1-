"""Ensure style-wise diagnostics cannot loosen the pooled image constraints."""
import unittest
import numpy as np
import stylebound as s


class StyleBudget(unittest.TestCase):
    def test_pool(self):
        # Different sizes in each channel group. The three styles have equal pixel counts.
        blocks=np.stack([np.eye(48)*(j+1.) for j in range(3)])
        for limits in s.budgets(blocks).values():
            self.assertEqual(limits.shape,(3,3))
            np.testing.assert_allclose(np.sqrt((limits**2).mean(0)),s.GOAL,atol=1.e-12,rtol=0.)

    def test_mask(self):
        self.assertEqual([len(x)for x in s.BASES.values()],[20,32,44])
        self.assertLess(set(s.BASES['total']),set(s.BASES['common']))
        self.assertLess(set(s.BASES['common']),set(s.BASES['full']))

    def test_shape(self):
        with self.assertRaises(ValueError):
            s.budgets(np.eye(48))
        with self.assertRaises(ValueError):
            s.budgets(np.zeros((3,48,48)))

    def test_target_order(self):
        rng=np.random.default_rng(1554)
        data=rng.normal(size=(100,48))
        w=rng.normal(size=44)
        y=data[:,:44]@w
        out=s.measures(data.T@data/len(y),w)
        expected=[np.sqrt(np.mean((y-v)**2))for v in (data[:,44],data[:,46],np.zeros(len(y)),data[:,45])]
        np.testing.assert_allclose(out,expected,atol=1.e-12,rtol=0.)
