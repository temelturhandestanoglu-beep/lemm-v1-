import unittest
import numpy as np
import arc

class Arc(unittest.TestCase):
    def data(self):
        return tuple(np.random.default_rng(i).normal(size=(2048,3)).astype('f4')/30 for i in range(4))

    def test_rotation(self):
        f,n,o,g=self.data()
        length=lambda x:np.sqrt((x*x).sum(-1))
        z=arc.project(f,n,o,g,np.ones((len(f),1),'f4'))
        np.testing.assert_allclose(length(z),length(g),rtol=1e-6,atol=1e-7)

    def test_identity(self):
        f,n,o,g=self.data()
        self.assertTrue(np.array_equal(arc.project(f,n,n,g,1),g))
        self.assertTrue(np.array_equal(arc.project(f,n,o,g,0),f))

    def test_opposite(self):
        f,n,o,g=self.data()
        self.assertTrue(np.array_equal(arc.project(f,n,-n,-f,.5),f))

    def test_invalid(self):
        for args,_,_ in arc.p.stimuli('invalid','axis',1):
            self.assertTrue(np.array_equal(arc.estimate(*args),args[1][:,0]))

    def test_unique_estimator(self):
        src=arc.source()
        for token in ('pair_strength(', 'v4_picture(', 'predict_other(', 'estimateTwoOld('):
            self.assertNotIn(token,src)
        self.assertEqual(src.count('estimateTwo('),2)
