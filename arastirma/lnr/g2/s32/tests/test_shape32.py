import unittest
import numpy as np
import shape32 as s


class Geometry(unittest.TestCase):
    def test_signed_halo(self):
        a = np.array([-.03,0.,.04,.0003])
        z = s.signed(a,2.)
        self.assertEqual(z["positive"]["count"],1)
        self.assertEqual(z["negative"]["count"],1)
        self.assertEqual(z["positive"]["peak"],.04)
        self.assertEqual(z["negative"]["peak"],-.03)
        self.assertEqual(z["positive"]["width"],.5)
        self.assertAlmostEqual(z["negative"]["energy"],.0009)

    def test_lost_extra_and_displaced(self):
        mask = np.zeros((1,20))
        mask[:,6:12] = 1.
        same = s.edges(mask,mask)
        self.assertEqual(same["position"]["peak"],0.)
        gone = s.edges(mask,mask*0)
        self.assertEqual(gone["lost"],2)
        self.assertEqual(gone["vanished"],1)
        self.assertIsNone(gone["position"]["mean"])
        split = mask.copy()
        split[:,8:10] = 0.
        self.assertEqual(s.edges(mask,split)["doubled"],1)
        self.assertEqual(s.edges(mask,split)["extra"],2)
        self.assertEqual(s.edges(mask,np.roll(mask,1,-1))["position"]["peak"],1.)
        self.assertEqual(s.edges(mask,np.roll(mask,1,-1))["width"]["peak"],0.)

    def test_step_width(self):
        x = np.broadcast_to(np.arange(19)>=9,(5,19)).astype(float)
        shift = s.step(x,np.roll(x,1,axis=-1))
        self.assertEqual(shift["position"]["peak"],1.)
        self.assertAlmostEqual(shift["transition"]["peak"],0.)
        self.assertEqual(s.step(x,x*0)["lost"],5)

    def test_identity_and_preclip(self):
        def identity(x):
            return np.zeros_like(x),x
        summary = s.gray(identity)
        self.assertEqual(summary["white"],0)
        self.assertEqual(summary["x24"]["post"],summary["x24"]["input"])
        self.assertEqual(s.gray(lambda x:(.3*x,x*1.3))["white"],48*24)
        for name in s.FAMILIES:
            row = s.family(identity,name)
            self.assertGreater(row["edge_n"],64)
            self.assertEqual(row["lost"],0)
            self.assertEqual(row["extra"],0)
            self.assertEqual(row["flicker"]["peak"],0.)
            self.assertEqual(row["position"]["peak"],0.)
            for v in row["scales"].values():
                self.assertEqual(v["screen"]["lost"],0)
                self.assertEqual(v["screen"]["extra"],0)

    def test_identity_motion(self):
        identity = lambda x:(np.zeros_like(x),x)
        row = s.events(identity)
        self.assertEqual(row["reverse_max"],0.)
        self.assertFalse(row["censored"])
        self.assertEqual(row["frames_to_return"],0)
        self.assertEqual(row["hud"]["semi"]["peak"],0.)
        self.assertEqual(s.alignment(identity)["max_inner"],0.)


if __name__=="__main__":
    unittest.main()
