"""Küçük yollar, koşu sınırları, maske ve gösterim denetimleri."""
from itertools import product
import unittest
import numpy as np
import endspan as e


class TestEndSpan(unittest.TestCase):
    def test_integer_enumeration(self):
        # 0 ve 5 sabit. Aradaki dört konuma her türlü tam sayı çıkış.
        h=np.array([[0,*z,5] for z in product(range(6),repeat=4)])
        a=np.full(len(h),2)
        t=e.bounds(h,a,np.ones((len(h),5),bool))
        np.testing.assert_array_equal(t["excess"],t["forward"]+t["backward"])
        np.testing.assert_array_equal((h==np.arange(6)).all(1),t["over"]==0)
        self.assertEqual(int((t["over"]==0).sum()),1)
        y=h.astype(float)
        y[0,0]=1.
        with self.assertRaises(AssertionError):e.bounds(y,a,np.ones((len(h),5),bool))

    def test_partial_only(self):
        # Kayıp maskenin dışında kalabilir. V3 sabit iki kenarda değişim bir.
        h=np.arange(256)[None,:]
        h[:,20:40]+=1
        mask=np.zeros((1,255),bool)
        mask[:,10:12]=True
        q=e.bounds(h,np.array([23]),mask)
        self.assertEqual(q["anchor"][0],1)
        self.assertEqual(q["excess"][0],1)
        self.assertEqual(q["stable_excess"][0],0)
        self.assertEqual(q["stable_floor"][0],0)

    def test_runs(self):
        y=np.array([[0,3,2,4,3,8],[0,4,4,1,3,8]])
        m=np.array([[1,1,0,1,1],[1,0,1,0,1]],bool)
        v,n=e.run_bounds(y,m)
        np.testing.assert_array_equal(n,[2,3])
        np.testing.assert_array_equal(v,[2,9])
        floor,n=e.run_bounds(y,~np.ones_like(m))
        np.testing.assert_array_equal(floor,0)
        np.testing.assert_array_equal(n,0)

    def test_endpoint_and_path(self):
        rows,(x,p,q)=e.paths()
        self.assertEqual(len(rows),288)
        for j,r in enumerate(rows):
            np.testing.assert_array_equal(q[j,r["anchor"]]*255.,r["q"])
            np.testing.assert_array_equal(q[j,:,r["axis"]]*255.,np.arange(256))
            np.testing.assert_array_equal(np.ptp(x[j],0)+np.ptp(p[j],0),0.)
        np.testing.assert_array_equal(e.stored(q),q*255.)

    def test_other_channels(self):
        y=np.arange(256.)[None,:,None]*np.ones((1,1,3))
        y[0,2,1]=8.
        t=e.measure(y,np.array([0]),np.array([1]),np.ones((1,255),bool))
        self.assertEqual(t["over"][0],0)
        self.assertEqual(t["rgb_over"][0],2)

    def test_v3_rows(self):
        import runpy
        boost=runpy.run_path(str(e.D.parent/"koruma/quiet/quiet.py"))["boost"]
        args=tuple(z[::29]for z in e.paths()[1])
        out=e.separate_v3(*args)
        for i in range(len(out)):
            x,p,q=(v[i:i+1]for v in args)
            np.testing.assert_array_equal(out[i:i+1],q+boost(x,p,q))


if __name__=="__main__":unittest.main()
