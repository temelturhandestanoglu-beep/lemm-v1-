from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import route6 as r


class Controls(unittest.TestCase):
    def test_band_and_loss(self):
        t=np.ones((12,12,3),"f")*.2
        t[:,6:]=.5
        q=r.detail(t,t)
        self.assertEqual((q["total_mse"],q["edge_loss"]),(0.,0.))
        q=r.detail(t+.1,t)
        self.assertLess(q["detail_mse"],1e-12)
        self.assertAlmostEqual(q["dc_mse"],.01)
        self.assertEqual(q["edge_loss"],0.)
        self.assertEqual(r.detail(1.-t,t)["edge_loss"],1.)
        self.assertIsNone(r.detail(t,t*0)["edge_loss"])

    def test_wrong_pixels(self):
        a=np.array([0,255],dtype='u1')
        self.assertEqual(r.worst(a,a[::-1]),255)

    def test_alpha_separate(self):
        a={k:np.full((2,2,4),255,'u1') for k in "XDBUTYZP"}
        a["D"][0,0,3]=7
        result=r.alpha(a)
        self.assertEqual(result["max"]["XD"],248)
        self.assertEqual(result["max"]["ZP"],0)
        self.assertEqual(result["changed"]["XD"],1)
        self.assertEqual(result["range"]["D"],[7,255])

    def test_preflight(self):
        q=[dict(frame=i,tick=2*i,valid=True,hashes={"X":str(i)}) for i in range(1,4)]
        self.assertTrue(r.complete(q))
        self.assertFalse(r.complete(q[:2]))
        self.assertFalse(r.complete(q[:2]+[q[0]]))
        q[2]["valid"]=False
        self.assertFalse(r.complete(q))
