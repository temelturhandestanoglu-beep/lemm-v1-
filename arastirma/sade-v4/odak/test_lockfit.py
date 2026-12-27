import copy,unittest
import numpy as np
import lockfit as fit

class Fit(unittest.TestCase):
    def test_box(self):
        r=np.random.default_rng(18104)
        for dtype in (np.float64,np.float32):
            q=r.uniform(size=(490,3)).astype(dtype)
            d=r.uniform(-.3,.3,q.shape).astype(dtype)
            lo,hi=fit.rgb.bounds(q)
            y=fit.rgb.protect(q,d)
            v=fit.safety(q,y)
            self.assertEqual(v.dtype,q.dtype)
            self.assertTrue(np.all((lo<=v)&(v<=hi)))
            self.assertLessEqual(np.max(abs(y-v))*255.,.06252)
            np.testing.assert_array_equal(fit.safety(q,np.zeros_like(d)),np.zeros_like(d))
    def test_stages(self):
        goal=np.array([[7.46,14.03,1.94]])
        values={k:[[7.4,14.1,2.,3.9]]*3 for k in fit.STAGES}
        self.assertTrue(np.all(fit.margin(values,goal)>0))
        for k in fit.STAGES:
            z=copy.deepcopy(values)
            z[k][0]=[7.5,14.,1.93,3.9]
            self.assertTrue((fit.margin(z,np.tile(goal,(3,1)))[0]<0).all())
    def test_record(self):
        doc=fit.read('lockfit')
        fit.verify(doc)
        for k in ('weights','measures'):
            alt=copy.deepcopy(doc)
            step=alt['history']['pooled']['7.46'][0]
            if k=='weights':step[k][1]+=.01
            else:step[k]['stored'][0][0]=50.
            with self.assertRaises(AssertionError):fit.verify(alt)
