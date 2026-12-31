import unittest
from copy import deepcopy

import numpy as np

from assess import identity_scene as u


class StressTest(unittest.TestCase):
    def test_families(self):
        for m in ("fp32","srgb8"):
            rows=u.new_shapes(lambda x:(np.zeros_like(x),x),m)
            self.assertEqual(len(rows["families"]),8)
            self.assertTrue(rows["passed"])
            self.assertEqual(rows["flicker"]["mean"],0.)

    def test_shift(self):
        fn=lambda x:(np.roll(x,1,2)-x,np.roll(x,1,2))
        self.assertFalse(u.new_shapes(fn,"fp32")["passed"])

    def test_no_new_trace(self):
        d=u.archived()["fp32"]
        d["Y"]=deepcopy(d["R42"])
        self.assertEqual(u.zero_violations(d),[])
        d["Y"]["dark"]["normal"]["ghost2"]=1e-10
        self.assertEqual(u.zero_violations(d),[["dark","normal","ghost2"]])
        d["Y"]["slats"]["input_sha256"]="substituted"
        with self.assertRaises(ValueError):
            u.zero_violations(d)

    def test_traces(self):
        controls=u.t.controls()
        self.assertAlmostEqual(controls["jump"],.07)
        self.assertEqual(controls["legacy"],0.)
        self.assertGreater(controls["excluded_taps"],0)
        self.assertAlmostEqual(controls["fractional"],0.)
        self.assertIsNone(controls["lighting_excluded"])


class SharedGeometry(unittest.TestCase):
    def test_equal_preclip(self):
        from assess.together import Inputs
        models={v:u.pnet.Pixel(v).eval() for v in (15,18,20)}
        batch=Inputs(models.copy())
        rng=np.random.default_rng(391)
        x=rng.random((3,13,14,3),dtype="f")
        z=rng.random((3,13,14,3),dtype="f")
        for name,model in models.items():
            for image in (x,z,x,x.swapaxes(1,2)):
                actual=batch.apply(name,image)
                expected=u.pnet.pre(model,np.ascontiguousarray(image))
                np.testing.assert_array_equal(expected[0],actual[0])
                np.testing.assert_array_equal(expected[1],actual[1])
            batch.release(name)


class SharedTemporal(unittest.TestCase):
    def test_identity_and_exposure(self):
        from assess import times
        refs=u.archived()
        item,rows,methods=times.assess(lambda x:x,refs["fp32"],"fp32")
        self.assertTrue(item["pass"])
        self.assertEqual(len(methods),8)
        self.assertEqual(len(rows),16)
        self.assertEqual(item["unresolved_dark"],0)
