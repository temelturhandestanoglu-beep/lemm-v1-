import unittest
import numpy as np
from summary import read
import nullmodel
import sensitivity_end

class Colour(unittest.TestCase):
    def test_null_space(self):
        d=read('sensitivity')
        sensitivity_end.s.verify(d)
        rows=[v[-1]['weights']for j in d['modes'].values()for v in j['fits'].values()]
        self.assertEqual(len(rows),13)
        self.assertEqual(len(set(map(tuple,rows))),8)
        self.assertEqual([m['null']for m in d['modes'].values()],[32,20])

    def test_after_limiter(self):
        doc=read('sensitivity_end')
        self.assertEqual(sensitivity_end.summarize(doc),doc['summary'])
        v=doc['summary']['methods']
        self.assertGreater(v['mixed/32']['post'],.05)
        self.assertEqual([v['mixed/'+str(k)]['new']for k in (20,24,28,32)],[0,0,1,0])

    def test_algebra(self):
        x,p,q,u=np.random.default_rng(4148).random((4,53,16,3))
        args=x,p,q,None,1,None,q-p,1.,0.,None
        values=nullmodel.batch(args)
        basis=nullmodel.env['basis']
        for name,row in nullmodel.plans.items():
            self.assertEqual(list(values),list(nullmodel.dims))
            def free(a):
                features=basis['features'](x,q-x,(q-a)-(a-x))
                return sum(k*v for k,v in zip(row['weights'],features,strict=True))
            direct=free(p)
            np.testing.assert_allclose(values[name],q+nullmodel.env['limit'](q,direct),rtol=0.,atol=1.e-14)
            difference=direct-free(u)
            np.testing.assert_allclose(difference-difference[...,1:2],0.,rtol=0.,atol=1.e-12)
            if name=='basalt':
                np.testing.assert_array_equal(difference,0.)
            other=nullmodel.batch((*args[:3],np.nan,*args[4:]))
            np.testing.assert_array_equal(values[name],other[name])
