from pathlib import Path
import sys
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from temporal import evaluate as e


class Surface(unittest.TestCase):
    def test_late_jump_and_interpolation(self):
        result=e.controls()
        self.assertAlmostEqual(result["jump"],.07,places=6)
        self.assertAlmostEqual(result["legacy"],0.,places=6)
        self.assertAlmostEqual(result["unrelated"],.11,places=6)
        self.assertAlmostEqual(result["still_jump"],.07,places=6)
        self.assertAlmostEqual(result["legitimate"],0.,places=6)
        self.assertLess(result["fractional"],1.e-6)
        self.assertGreater(result["excluded_taps"],0)

    def test_forward_backward(self):
        q=e.episode(3)
        same=lambda x:x.copy()
        a=e.cause(q,same)
        self.assertEqual(a["past"],0.)
        self.assertEqual(a["future"],0.)
        self.assertEqual(a["current_on_reveal"],0.)
        for direction,key in ((1,"past"),(-1,"future")):
            def lag(x):
                return .7*x+.3*np.roll(x,direction,axis=0)
            self.assertGreater(e.cause(q,lag)[key],.001)

    def test_spatial(self):
        q=e.episode(2)
        def leak(x):
            return .5*x+.25*np.roll(x,-1,axis=2)+.25*np.roll(x,1,axis=2)
        a=e.cause(q,leak)
        self.assertEqual(a["past"],0.)
        self.assertEqual(a["future"],0.)
        self.assertGreater(a["current_on_reveal"],.001)

    def test_two_signs_and_censor(self):
        row=e.controls()
        self.assertGreater(row["ghost1"],0.)
        self.assertGreater(row["reverse2"],0.)
        self.assertTrue(row["censored"])
        self.assertIsNone(row["fade_ms"])
        self.assertIsNone(row["lighting_excluded"])

    def test_surface_support(self):
        for family in range(8):
            q=e.episode(family)
            ages=e.m.ages(q)
            self.assertFalse(ages[:9].any())
            for name,mask in e.spans(ages):
                self.assertGreaterEqual(int(mask.sum()),64,(name,family))
            self.assertTrue((q["x"][ages>0]==q["x0"][ages>0]).all())

    def test_cuts_restarts_depth_and_unavailable(self):
        for name in ("cut","reset","valid","hud","depth","uv","mixed","mv"):
            with self.subTest(name=name):
                q=e.jump_case()
                if name=="reset":
                    q[name]=np.zeros(len(q["x"]),bool)
                if name in ("depth","uv","mv"):
                    q[name][10]=np.nan
                else:
                    q[name][10]=name!="valid"
                rows=e.measure(q,q["x"],q["x0"])
                self.assertIsNone(rows["surface_jump23"])
                self.assertEqual(rows["surface_jump23_n"],0)

    def test_centred_recovery_and_censored_departure(self):
        q=e.jump_case()
        y=q["x"].copy()
        y[9,...,0]+=.03
        y[10,...,0]-=.04
        info=e.measure(q,y,q["x0"])
        self.assertEqual(info["any_last_visible"],2)
        self.assertAlmostEqual(info["any_fade_ms"],2000/60)
        self.assertFalse(info["any_present_at_end"])
        q["cut"][11]=True
        info=e.measure(q,y,q["x0"])
        self.assertTrue(info["any_unresolved"])
        self.assertIsNone(info["any_fade_ms"])

    def test_motion_fade_detection(self):
        def gate(x):
            y=x+.02
            y[3:6]=x[3:6]
            return y
        good=e.same_surface(lambda x:x+.02,"fp32")
        bad=e.same_surface(gate,"fp32")
        self.assertEqual(good["peak"],0.)
        self.assertAlmostEqual(bad["peak"],.02,places=6)
        self.assertGreater(bad["groups"]["fast"]["max_diff"],0.)

    def test_changed_light_and_history(self):
        q=e.jump_case()
        q["t0"][9]+=.09
        r=e.measure(q,q["x"],q["x0"])
        self.assertIsNone(r["ghost1"])
        self.assertGreater(r["changed_n"],0)
        q=e.episode(7)
        result=e.cause(q,lambda x:x.copy())
        self.assertGreater(result["current_rgb_difference"],.9)
