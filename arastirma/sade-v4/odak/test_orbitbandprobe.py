"""Karşılaştırma, altkümeler ve ham renk koşulunun bağımsız denetimleri."""
import unittest
from unittest.mock import patch
import orbitbandprobe as p
import numpy as np

class Probe(unittest.TestCase):
    def test_two_channels(self):
        a=np.array([[5.,6.,7.],[10.,11.,12.],[1.,0.,0.]])
        b=a+[[2.,2.,2.],[1.,-1.,1.],[0.,0.,-1.]]
        np.testing.assert_array_equal(p.raw_colour(a,b),[0.,2.,1.])
        np.testing.assert_array_equal(p.raw_colour(a,b),p.g.old.delta(a,b))

    def test_analytic_failure(self):
        r=dict(n=6*p.bank.N,raw_colour=0,peak={"raw_colour":{"value":.99}})
        rows={k:{"high":{"all":r}} for k in p.bank.CASES}
        def status(valid):
            return p.checks(rows,{"high":dict(valid=valid,training=False,limits=dict.fromkeys(rows,1.))})["high"]
        self.assertFalse(status(False)["raw_passed"])
        self.assertTrue(status(True)["raw_passed"])
        r["raw_colour"]=1
        r["peak"]["raw_colour"]["value"]=1.04
        self.assertFalse(status(True)["raw_passed"])

    def test_no_reference(self):
        x,p0,q=p.bank.samples()[:128,:,1,1].transpose(1,0,2)/1020.
        with patch.object(p.g.old,"v3",side_effect=AssertionError):
            out=p.display(x,p0,q,p.params(),p.g.weights())
        for n in p.NAMES:
            np.testing.assert_array_equal(out[n]["byte"],np.rint(out[n]["half"]))

    def test_controls(self):
        d=p.read("orbitbandprobe")
        self.assertTrue(p.verify(d))
        d["rows"]["P"]["olive"]["rgb"]["peak"]["box_rgb"]["value"]+=.000001
        with self.assertRaises(AssertionError):p.verify(d)

    def test_changes(self):
        d=p.read("orbitbandprobe")
        d["rows"]["Q"]["free"]["colour"]["vs_guard"]["byte_colour"]["removed"]+=1
        with self.assertRaises(AssertionError):p.verify(d)

    def test_lost_flag(self):
        d=p.read("orbitbandprobe")
        row=d["checks"]["low"]
        row["raw_passed"]=not row["raw_passed"]
        with self.assertRaises(AssertionError):p.verify(d)

if __name__=="__main__":unittest.main()
