from itertools import product
import unittest
import numpy as np
import wallspan as w


class TestSpan(unittest.TestCase):
    def test_integer(self):
        rng=np.random.default_rng(55273)
        masks=np.array(list(product((False,True),repeat=5)),bool).T
        e=rng.integers(-2,3,(5,32,3))
        fixed,integer,real=w.forced(e,masks)
        self.assertTrue(np.all(fixed<=real)and np.all(real<=integer))
        ways=np.array(list(product(range(-2,3),repeat=5)))
        costs=(np.diff(ways,axis=1)**2).sum(1)
        for j,m in enumerate(masks.T):
            lowest=0
            for v in e[:,j].T:
                lowest+=costs[(ways[:,~m]==v[~m]).all(1)].min()
            self.assertEqual(integer[j],lowest)

    def test_menu(self):
        e=np.random.default_rng(5429).integers(-255,256,(4,5,11,3))
        mae,sse=w.menu(e)
        paths=np.array(list(product(range(4),repeat=5)))
        curves=e[paths,np.arange(5)]
        np.testing.assert_array_equal(sse,(np.diff(curves,axis=1)**2).sum((1,3)).min(0))
        np.testing.assert_array_equal(mae,np.abs(curves).sum((1,3)).min(0))

    def test_path(self):
        e=np.zeros((6,3,3),int)
        e[5,:,0]=[1,7,-7]
        m=np.ones((6,3),bool)
        m[[0,-1]]=False
        a,b,c=w.forced(e,m)
        np.testing.assert_array_equal(a,[0,0,0])
        np.testing.assert_array_equal(b,[1,11,11])
        np.testing.assert_allclose(c,[.2,9.8,9.8],atol=1.e-12,rtol=0.)


if __name__=='__main__':
    unittest.main()
