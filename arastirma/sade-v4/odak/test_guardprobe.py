"""Adımlar, altkümeler ve arşiv eşleşmesi."""
import unittest
from unittest.mock import patch
import numpy as np
import guardprobe as g

class GuardProbe(unittest.TestCase):
    def test_no_reference(self):
        x,p,q=g.bank.samples()[:64,:,1,1].transpose(1,0,2)/1020.
        with patch.object(g.old,"v3",side_effect=AssertionError):
            y=g.display(x,p,q,g.weights())
        for name,key in g.CONTROLS.items():
            baseline=g.old.output(key,x,p,q)
            for k in g.STAGES:np.testing.assert_array_equal(y[name][k],baseline[k])

    def test_two_directions(self):
        a=np.full((2,3),12)
        b=a+[[1,-1,1],[2,2,2]]
        t=g.steps({k:a for k in g.STAGES},{k:b for k in g.STAGES})
        np.testing.assert_array_equal(t["byte_colour"],[2,0])
        np.testing.assert_array_equal(t["byte_rgb"],[1,2])
        m=g.masks(a,b)
        np.testing.assert_array_equal(m["colour"],[False,True])
        self.assertFalse(m["rgb"].any())

    def test_control(self):
        v=g.read("guardprobe")
        self.assertTrue(g.verify(v))
        v["rows"]["P"]["olive"]["colour"]["raw_rgb"]+=1
        with self.assertRaises(AssertionError):g.verify(v)

    def test_pair(self):
        v=g.read("guardprobe")
        v["rows"]["opposite"]["guard.turn"]["rgb"]["vs_turn"]["byte_colour"]["added"]+=1
        with self.assertRaises(AssertionError):g.verify(v)

if __name__=="__main__":unittest.main()
