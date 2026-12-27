import unittest,numpy as np
import crossroom as r

class Room(unittest.TestCase):
    def test_features(self):
        x,p=np.random.default_rng(3817).uniform(size=(2,4096,3))
        m=r.design(x,p)
        self.assertEqual(m.shape,(4096,69))
        self.assertEqual(np.linalg.matrix_rank(m),69)
        np.testing.assert_array_equal(r.design(x,x),np.zeros_like(m))

    def test_grid(self):
        rng=np.random.default_rng(286)
        for dim in (6,12,36):
            v=rng.uniform(size=69+dim+30)
            v[-30:]=rng.dirichlet([1.]*5,size=6).ravel()
            q=r.snap(v)
            self.assertTrue(r.legal(q))
            q[-5:]=1.
            self.assertFalse(r.legal(q))

    def test_repair(self):
        rng=np.random.default_rng(29)
        v=r.snap(rng.uniform(size=105)*.1)
        p=rng.normal(size=(15,106,106))
        mat=p@p.transpose(0,2,1)
        w,n=r.repair(mat,v)
        self.assertTrue(r.legal(w))
        self.assertLess(r.maximum(mat,w),r.maximum(mat,v))
        self.assertGreater(n,0)

if __name__=='__main__':unittest.main()
