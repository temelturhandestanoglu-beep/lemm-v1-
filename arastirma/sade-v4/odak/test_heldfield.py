"""Kör temiz çift üretimi ve ölçümlerin doğrulanması."""
import unittest
from unittest.mock import patch
import heldfield as h
import numpy as np

class Heldfield(unittest.TestCase):
    def test_split(self):
        s=list(h.specs())
        self.assertEqual(len(s),72)
        self.assertEqual(len({r['key'] for r in s}),72)
        transform={r['transform'] for r in s}
        images={r['image'] for r in s}
        self.assertEqual(len(transform),24)
        self.assertEqual(len(images),72)
        self.assertFalse(images&transform)
        for r in s:
            x,p,q,z=h.make(r)
            self.assertTrue(all(not v.flags.writeable for v in (x,p,q,z)))
            np.testing.assert_array_equal(h.transform(r["family"],r["transform"])(q),z)
            if r["family"]=="focus":
                for a,b in zip((x,p,q),(p,q,z)):
                    self.assertTrue(((b-a)*(a-h.blur(a))>=0.).all())

    def test_calls(self):
        calls=[]
        def op(x):
            calls.append(x)
            return x*.5
        with patch.object(h,"transform",return_value=op) as f:
            seq=h.make(next(h.specs()))
        f.assert_called_once()
        self.assertEqual(len(calls),3)
        self.assertTrue(all(c is v for c,v in zip(calls,seq[:3],strict=True)))
        np.testing.assert_array_equal(seq[-1],seq[0]/8.)

    def test_blur(self):
        x=np.zeros((9,9,3))
        x[4,4]=1.
        y=h.blur(x)
        np.testing.assert_array_equal(y.sum((0,1)),1.)
        np.testing.assert_array_equal(y[3:6,3:6,0],np.outer([1,2,1],[1,2,1])/16.)
        np.testing.assert_array_equal(h.blur(x+1.),y+1.)

    def test_encode(self):
        x=np.full((64,64,3),.3)
        x[:4]=1.
        for code,expected in zip(h.CODES,[.3,float(np.float16(.3)),77./255.],strict=True):
            y=h.encode(x,code)
            self.assertEqual(y.shape,(56,56,3))
            np.testing.assert_array_equal(y,expected)

    def test_reverse_and_detail(self):
        q=np.full((56,56,3),.5)
        u=(np.indices((56,56)).sum(0)%2)[...,None]*.25
        t=h.f.measure(q-u,q+u,q)
        self.assertEqual(t["reverse"],56**2//2)
        self.assertEqual(t["zero"],56**2//2)
        self.assertAlmostEqual(t["detail"],127.5)
        cases={"low":{n:h.f.measure(q,q,q) for n in h.NAMES},"high":{n:t for n in h.NAMES}}
        a=h.aggregate(cases)["V3"]
        self.assertEqual(a["worst"],"high")
        self.assertAlmostEqual(a["rms"],63.75)
        self.assertAlmostEqual(a["mae"],31.875)

    def test_archive(self):
        if not (h.D/"evidence/heldfield.json").exists():self.skipTest("İlk üretim bekleniyor")
        data=h.read("heldfield")
        self.assertTrue(h.verify(data))
        data["cases"]["stored"]["focus/4/dots"]["guard.turn"]["rms"]+=1.
        with self.assertRaises(AssertionError):h.verify(data)

if __name__=="__main__":unittest.main()
