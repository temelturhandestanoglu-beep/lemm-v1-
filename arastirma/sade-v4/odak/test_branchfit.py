"""Sentetik farklar ve bozulma denetimleri. Görüntü dosyası okunmaz."""
import unittest
import branchfit as b
import numpy as np


class TestBranch(unittest.TestCase):
    def test_neutral(self):
        x,p,q=b.generate(count=125)
        m,c=b.basis(x,x,x)
        np.testing.assert_array_equal(m,0.)
        np.testing.assert_array_equal(c,0.)
        np.testing.assert_allclose(b.extra(x,p,p+(p-x)),0.,atol=1.e-20)
        np.testing.assert_allclose(b.basis(x,p,q)[1].sum(1),0.,atol=1.e-14)

    def test_step(self):
        x,p,q=b.generate(count=91)
        w=np.random.default_rng(32).uniform(-1.,1.,28)
        def out(v):
            m,c=b.basis(x,v,q)
            return q+(m@w[:22])[:,None]+c@w[22:]
        pairs=b.secants(x,p,q)@w
        diff=np.concatenate([(out(p+k/255.)-out(p))*255. for k in np.eye(3)])
        np.testing.assert_allclose(abs(diff).max(1),abs(pairs).max(1),atol=1.e-11,rtol=0.)

    def test_record(self):
        d=b.read("branchfit")
        b.verify(d)
        d["trials"]["broad"][-1]["weights"][22]=1.01
        with self.assertRaises(AssertionError):b.verify(d)

    def test_corrupt(self):
        d=b.read("branchfit")
        d["labels"][0]="Q"
        with self.assertRaises(AssertionError):b.verify(d)
        data=d["bank"]
        data["results"]["P"]["rgb"]["stable"]["over"][-1][-1]+=1
        with self.assertRaises(AssertionError):b.checkbank(data)


if __name__=="__main__":unittest.main()
