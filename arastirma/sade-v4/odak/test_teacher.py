import unittest
import numpy as np
import teacher as t

class Teacher(unittest.TestCase):
    def test_omp(self):
        a=np.eye(5)
        z=np.column_stack((a,a[:,1],2*a[:,3]+a[:,1]))
        path=t.omp(z.T@z,2)
        self.assertEqual([r['id'] for r in path],[3,1])
        self.assertAlmostEqual(path[-1]['error'],0.)
    def test_identity(self):
        q=np.random.default_rng(54092).uniform(size=(100,3))
        names,m=t.design(q,q,q)
        self.assertEqual(m.shape,(100,len(names)))
        np.testing.assert_array_equal(m,0.)
    def test_record(self):
        t.verify(t.read('teacher'))
