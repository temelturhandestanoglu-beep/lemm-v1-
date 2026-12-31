import unittest

import numpy as np

from assess import paired as p


def fixture(n, metric="all", v=.01):
    def entry(x):
        return dict(values={metric:x}, n={metric:64})
    return {str(i):{"X":entry(.03), "S32":entry(.02),
                    "G32":entry(.005), "Y":entry(v+i*.00001)}
            for i in range(n)}


class PairTest(unittest.TestCase):
    def test_counts(self):
        for n in (7,8,9):
            with self.subTest(n=n):
                rec=p.retention(fixture(n), "all", 0.)
                self.assertEqual(rec["reliable"], n>=8)
                self.assertEqual(rec["K"] is None, n<8)
                self.assertEqual(rec["K_ci"] is None, n<8)
                self.assertEqual(rec["margin100"]["n"], n)
                self.assertEqual(rec["loss"]["ci"] is None, n<8)
                if n>=8:
                    self.assertGreater(rec["K"], 1.)
                    self.assertAlmostEqual(rec["K"], 2-.0005*(n-1))
                    arr=np.array([.01-i*.00001 for i in range(n)])
                    idx=np.random.default_rng(2027).integers(n,size=(4000,n))
                    expected=np.percentile(arr[idx].mean(1),[2.5,97.5])
                    np.testing.assert_allclose(rec["margin100"]["ci"],expected)

    def test_masks_and_noise(self):
        d=fixture(9)
        for r in d["0"].values():
            r["n"]["all"]=63
        self.assertEqual(p.retention(d,"all",0.)["A"]["n"],8)
        self.assertFalse(p.retention(d,"all",.011)["reliable"])
        d["1"]["Y"]["n"]["all"]=62
        with self.assertRaises(ValueError):
            p.retention(d,"all",0.)

    def test_direction(self):
        d=fixture(9)
        for i, row in enumerate(d.values()):
            for n,v in row.items():
                v["direction"]={"all":{"gain":.8 if n=="Y" else .6,"n":64}}
        self.assertAlmostEqual(p.delta(d,"Y","G32","all","gain")["mean"],.2)
        self.assertEqual(p.delta(d,"Y","G32","all","gain")["n"],9)

    def test_guard(self):
        for n in (7,8,9):
            blocked,missing=p.trail_flags({"ghost1":p.delta(
                fixture(n,"ghost1",.005), "Y","G32","ghost1")},("ghost1",))
            self.assertEqual(bool(missing), n<8)
            self.assertEqual(bool(blocked), n>=8)
        self.assertEqual(p.trail_flags({"ghost1":{"mean":1e-6,"n":9}},("ghost1",)),([],[]))

    def test_no_unpaired_or_nonfinite(self):
        d=fixture(9)
        d["0"]["Y"]["values"]["all"]=float("nan")
        with self.assertRaises(ValueError):
            p.delta(d,"Y","X","all")
        del d["0"]["Y"]
        with self.assertRaises(ValueError):
            p.delta(d,"Y","X","all")

    def test_screen_is_not_final(self):
        rec=p.retention(fixture(9,v=.0205), "all", 0.)
        self.assertTrue(rec["passes90"])
        self.assertFalse(rec["passes100"])
        self.assertAlmostEqual(rec["loss"]["maximum"], .00058)
        self.assertEqual(rec["worst"], "8")
        self.assertEqual([x[0] for x in rec["loss"]["worst3"]],["8","7","6"])


class SharedFeatures(unittest.TestCase):
    def test_full_images(self):
        import torch,pnet
        from assess.quick import forward
        rng=np.random.default_rng(391)
        xs=rng.random((4,9,11,3),dtype="f")
        methods={v:pnet.Pixel(v).eval() for v in (15,16,17,18,19,20,21)}
        for k,y in forward(methods,xs).items():
            np.testing.assert_array_equal(y,pnet.infer(methods[k],xs))

    def test_archive_controls(self):
        from assess.quick import archive,controls,summarize
        refs=archive()
        key="light32_fp32"
        rows={k:controls(refs,key,k) for k in refs["R42"][key]["rows"]}
        for q in rows.values():q["Y"]=q["R42"]
        r=summarize(rows,"light32",0.)
        self.assertIn("ghost2",r["flags"]["trails"])
        self.assertIn("R52 reverse2",r["flags"]["joint"])
        self.assertIsNone(r["paired"]["Y"]["all"]["K"])
        self.assertEqual(r["contrast"]["R42"]["all"]["maximum"],0.)


class Mixed(unittest.TestCase):
    def test_worst_counts(self):
        from assess.mixed import summary
        rows={str(i):{"a":dict(n=64,mae=.003*i,raw=.002,effect=.1,twin=.1,
                              texture=.2,chroma=.1,saturation=.1)} for i in range(9)}
        a=summary(rows,"a")
        self.assertTrue(a["supported"])
        self.assertEqual(a["loss_vs_x"]["worst"],"8")
        rows["8"]["a"]["n"]=63
        rows["7"]["a"]["n"]=63
        b=summary(rows,"a")
        self.assertFalse(b["supported"])
        self.assertIsNone(b["loss_vs_x"]["ci"])
