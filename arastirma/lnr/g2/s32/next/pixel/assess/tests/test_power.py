import unittest

import numpy as np

from assess import power as w


class Calibrated(unittest.TestCase):
    def test_scaling_and_equal_weights(self):
        self.assertAlmostEqual(w.choose(.3,.07),.07/.3)
        self.assertEqual(w.choose(.1,.8),1.)
        self.assertEqual(w.choose(.7,-.4),0.)
        with self.assertRaises(ValueError):
            w.choose(0.,0.)
        data={"a-0":{"Y":.1},"a-1":{"Y":.3},"b-0":{"Y":.8}}
        self.assertAlmostEqual(w.average(data)["Y"],.5)
        self.assertEqual(sorted(set(w.strengths(1.).values())),[0.,.05,.25,.50,.75,1.])

    def test_control_projection(self):
        from temporal import evaluate as t
        src=t.episode(3)
        src.update(event=src["cut"],flash=src["cut"])
        scene=w.m.Scene(src,"fp32")
        z=scene.x.copy()
        z[:,:,:,0]+=.015
        actual=w.measured(scene,z,scene.x0)
        expected=w.compact(scene.score(z,scene.x0))
        self.assertEqual(actual,expected)

    def test_r42_forward(self):
        net=w.radiance.load(w.quick.NEXT/"models/r42.lnr")
        x=np.random.default_rng(2027).random((4,19,22,3),dtype="f")
        a=w.cached_r42(net,x,w.quick.extract(x))
        np.testing.assert_array_equal(a,w.radiance.infer(net,x))


class SharedCurves(unittest.TestCase):
    def test_endpoint_reuse_is_exact(self):
        from assess.curves import shared
        from temporal import evaluate as t
        src=t.episode(5)
        for mode in w.m.MODES:
            scene=w.m.Scene(src,mode)
            preds={"S32":(scene.x*.92,scene.x0*.91),"R42":(scene.x,scene.x0*.99)}
            cache={}
            for alpha in (.4,1.,0.):
                config={"S32":alpha,"R42":.5*alpha}
                self.assertEqual(shared(scene,preds,mode,config,cache),
                                 w.family(scene,preds,mode,config))
