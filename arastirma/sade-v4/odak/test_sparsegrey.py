import unittest
import numpy as np
import sparsegrey as g

class Grey(unittest.TestCase):
    def test_identity(self):
        x=np.random.default_rng(1122).uniform(size=(1024,3))
        a=g.scalar(x,x,x)
        self.assertEqual(len(set(a)),len(a))
        np.testing.assert_array_equal(np.array(list(a.values())),0.)
    def test_gram(self):
        x,p,q,n1,n3=np.random.default_rng(9).uniform(size=(5,1024,3))
        y=np.stack((x,p,q,n1,n3))
        names,b=g.moment(y)
        cols=[np.broadcast_to(z[:,None],x.shape)for z in g.scalar(x,p,q).values()]
        z=np.column_stack([a.ravel() for a in (*cols,g.centre(q-x),n1-q,n3-q,x-q,p-q)])
        np.testing.assert_allclose(b,z.T@z*255**2/x.size,atol=1.e-8,rtol=1.e-12)
    def test_p_invariant(self):
        x,p,q=np.random.default_rng(771).uniform(size=(3,1024,3))
        a=g.scalar(x,p,q)
        d=g.predict(x,p,q,list(a)[:10],np.arange(11)*.01)
        np.testing.assert_allclose(g.centre(d),.1*g.centre(q-x),atol=1.e-15)
    def test_record(self):
        g.verify(g.read('sparsegrey'))
