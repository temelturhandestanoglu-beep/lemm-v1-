import numpy as np,unittest
import roomfit as r

class Room(unittest.TestCase):
    def test_boundary(self):
        q=np.array([[0.,.6,.9],[1.,.3,.8],[.5,.4,.2]])
        d=r.capacity(q,4.)
        self.assertEqual(list(d[:2]),[0.,0.])
        self.assertAlmostEqual(d[-1],14./18.)
    def test_reduction(self):
        x,p,q,u,v=np.random.default_rng(67).uniform(size=(5,500,3))
        m=np.random.default_rng(11).normal(size=(500,9))
        b=r.gram(m,(x,q,u,v))
        f=np.repeat(m,3,axis=0)
        z=np.column_stack([f,*[w.ravel()for w in (u-q,v-q,x-q,-q)]])
        np.testing.assert_allclose(b,z.T@z*255.**2/x.size,rtol=0.,atol=1.e-8)
    def test_verify(self):
        r.verify(r.read('roomfit'))
