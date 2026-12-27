import unittest
from itertools import product
import numpy as np
import pathlimit as p


class TestLowerBound(unittest.TestCase):
    def test_against_all_paths(self):
        x=np.random.default_rng(72189).integers(-255,256,(4,5,7,3))
        all_paths=np.array(list(product(range(4),repeat=5)))
        rgb=x[all_paths,np.arange(5)]
        a=abs(rgb).sum((1,3))
        t=(np.diff(rgb,axis=1)**2).sum((1,3))
        c=((rgb[...,[0,2]]-rgb[...,1:2])**2).sum((1,3))
        for name,result in p.minimum(x).items():
            u,v,w=p.COSTS[name]
            np.testing.assert_array_equal(result,(u*a+v*t+w*c).min(0))

    def test_identical(self):
        e=np.random.default_rng(51082).integers(-255,256,(6,10,3))
        res=p.minimum(np.stack([e]*7))
        np.testing.assert_array_equal(res['A'],abs(e).sum((0,2)))
        self.assertEqual(len(res),17)
        np.testing.assert_array_equal(res['k0'],res['T']+res['A'])
        np.testing.assert_array_equal(res['all'],res['T']+res['A']+res['C'])

    def test_joint(self):
        x=np.array([[0,1],[2,2]],int)[:,:,None,None]*np.ones((1,1,1,3),int)
        out=p.minimum(x)
        self.assertGreater(out["k0"][0],out['A'][0]+out['T'][0])


if __name__=='__main__':
    unittest.main()
