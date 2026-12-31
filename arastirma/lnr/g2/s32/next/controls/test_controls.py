import unittest
from unittest.mock import patch
import numpy as np

from controls import train,score,compare
import score32


class ControlTests(unittest.TestCase):
    def test_training_support_and_hash(self):
        d=train.verified()
        self.assertEqual(len(d["config"]["train"]),8)
        self.assertFalse(set(d["config"]["train"])&set(train.probe.FAMILIES["dev"]))
        for s in train.SEEDS:
            methods=[d["models"][f"{m}-{s}"] for m in train.KINDS]
            self.assertEqual(len({r["order"] for r in methods}),1)
            self.assertTrue(all(r["initial"]!=r["final"] and r["curve"][-1]["step"]==400 for r in methods))
        d["models"]["refit-391"]["sha256"]="0"*64
        with patch.object(train,"read",return_value=d):
            with self.assertRaises(ValueError):
                train.verified()

    def test_affine(self):
        x=np.random.default_rng(1).random((2,21,19,3))
        w=np.array([[.3,.1,.25],[.2,.6,.1],[.2,.1,.4],[.01,.02,.03]])
        y=x@w[:3]+w[3]
        valid=np.ones(x.shape[:-1],bool)
        valid[0,:4]=False
        y[~valid]=0.
        np.testing.assert_allclose(train.color_fit([(x,y,valid,None)]),w,atol=1e-12)

    def test_controls_and_identity(self):
        methods,ids=train.methods()
        self.assertEqual(len(methods),21)
        self.assertEqual(len(ids),20)
        x=np.random.default_rng(391).random((2,23,27,3),dtype="f")
        for name,fn in methods.items():
            y=fn(x)
            self.assertEqual(y.shape,x.shape)
            self.assertTrue(np.isfinite(y).all())
            self.assertTrue(0<=y.min()<=y.max()<=1)
            self.assertEqual(np.array_equal(x,y),name in ("X","zero"))

    def test_matched_metric(self):
        d=train.stage.sequence("dev",3)
        scene=score.Scene(d)
        fn=train.evaluate2.classic
        for mode in ("srgb8","fp32"):
            actual=scene.score(fn,mode)
            ref=score32.pair(d,fn,mode)
            for k in ("mae","texture","gradient","chroma","clip","dark_flicker","ghost1",
                      "reverse2","background7p","moving_mae","mat1_mae","mat6_texture","surface_jump23"):
                self.assertAlmostEqual(actual["values"][k],ref[k],places=6)
                self.assertEqual(actual["n"][k],score32.nvalid(ref,k))

    def test_coverage_and_sign(self):
        a={i:dict(values={"mae":.1},n={"mae":64}) for i in range(8)}
        b={i:dict(values={"mae":.11},n={"mae":64}) for i in range(8)}
        self.assertGreater(compare.paired(a,b,"mae")["ci"][0],0)
        self.assertLess(compare.paired(b,a,"mae")["gain"],0)
        b[0]["n"]["mae"]=63
        self.assertIsNone(compare.paired(a,b,"mae")["ci"])
