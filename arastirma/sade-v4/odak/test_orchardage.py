import unittest
import numpy as np
import orchardage as c

class Isolate(unittest.TestCase):
    def test_identical(self):
        x=np.full((7,3),.12)
        for slot in (0,1):
            out=c.outputs(x,x,x,slot,0.)
            for value in out.values():np.testing.assert_array_equal(value,np.broadcast_to(x[:,None,:],value.shape))

    def test_full_gap(self):
        x,p,q=np.random.default_rng(1207).random((3,12,3))
        for slot in (0,1):
            out=c.outputs(x,p,q,slot,1.)
            for value in out.values():np.testing.assert_array_equal(value,out[0.])

    def test_event(self):
        x=np.full((8,3),.12)
        p=x+[.06,-.02,.01]
        q=p+[.014,.021,-.016]
        for slot in (0,1):
            a,b=(q-p,p-x)if slot else(p-x,q-p)
            y=x+a
            z=y+b
            out=c.outputs(x,y,z,slot,0.)
            np.testing.assert_array_equal(out[1.],out[0.])
            out=c.outputs(x,y,z,slot,0.,True)
            self.assertGreater(abs(out[1.]-out[0.]).max(),0.)
            np.testing.assert_array_equal(out[1.][:,::2],out[0.][:,::2])

if __name__=='__main__':unittest.main()
