import unittest
import numpy as np
import reflectvk as r


class TestPort(unittest.TestCase):
    def test_source(self):
        with self.assertRaises(AssertionError):r.program('unverified',r.weights('low'))
        with self.assertRaises(AssertionError):r.weights('high')

    def test_single(self):
        rng=np.random.default_rng(9037)
        clip=rng.integers(8,1013,(51,3,3))
        step=np.array([[0,4,0],[0,-4,0]])
        rows=r.prepare(clip,[step])
        self.assertEqual(rows.shape,(2,102,8,4))
        np.testing.assert_array_equal(rows[1,:,0,3],1.)
        np.testing.assert_array_equal(rows[0,:51,4,:3],rows[0,:51,5,:3])
        np.testing.assert_allclose(rows[0,51:,1:3,:3]-rows[0,:51,1:3,:3],
            np.broadcast_to(step/1020.,(51,2,3)),atol=1.e-7,rtol=0.)
        self.assertTrue(np.isnan(rows[:,:,3,:]).all())

    def test_events(self):
        a=np.zeros((4,3),int)
        b=a+np.array([[0,0,0],[1,-1,0],[2,2,2],[1,1,0]])
        self.assertEqual(r.events(a,b,{'colour':np.ones(4,bool),'rgb':np.ones(4,bool)}),
                         {'colour':1,'rgb':1})


if __name__=='__main__':
    unittest.main()
