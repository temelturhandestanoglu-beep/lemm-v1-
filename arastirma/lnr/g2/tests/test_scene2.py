import unittest

import numpy as np
import scene2


class PhysicalScene(unittest.TestCase):
    def test_partition(self):
        sets = [scene2.recipes(s) for s in ("train","dev","exam")]
        self.assertEqual([len(v) for v in sets], [16,4,8])
        self.assertEqual(len({r["family"] for r in sets[-1]}), 8)
        for i in range(3):
            for j in range(i):
                for field in ("family","seed","asset","path","light"):
                    a, b = ({r[field] for r in sets[k]} for k in (i,j))
                    self.assertFalse(a & b)

    def test_exact_transfer(self):
        seq = scene2.render(scene2.recipes("dev")[0])
        self.assertFalse(seq["occluded"][seq["cut"]].any())
        self.assertTrue(seq["occluded"].any())
        self.assertTrue(seq["changed"].any())
        self.assertTrue(np.all(seq["id"][seq["occluded"]] < 7))
        self.assertTrue(np.all(seq["valid"][seq["occluded"]]))
        self.assertTrue(np.any(seq["mixed"]))
        for m in range(1,7):
            self.assertGreaterEqual((seq["material"] == m).sum(), 64)
        background = (seq["id"] != 7) & ~seq["changed"]
        for key in ("x","t"):
            self.assertLessEqual(np.max(np.abs(seq[key][background]-seq[key+"0"][background])), 1e-6)
        self.assertGreater(np.mean(np.abs(seq["x"]-seq["t"])), 1e-5)
        self.assertGreater(np.max(np.abs(seq["mv"])), 2.)
        scene2.registration(seq)
        seq["t"][8] = np.roll(seq["t"][8], 1, axis=1)
        with self.assertRaises(ValueError):
            scene2.registration(seq)

    def test_reprojection(self):
        spec = scene2.recipes("train")[0]
        d = scene2.render(spec)
        x, y = scene2.U, scene2.V
        for k in range(1,scene2.F-1):
            c,s,t = scene2.pose(k-1,spec)
            j,i = x+d["mv"][k,...,0],y+d["mv"][k,...,1]
            wx,wy = c*j-s*i+t,s*j+c*i
            clean = d["valid"][k] & ~d["mixed"][k] & (d["id"][k]<7)
            shift = scene2.wind(k-1)[d["material"][k]]
            prev_uv = np.stack([wx-shift,wy],-1)
            np.testing.assert_allclose(prev_uv[clean],d["uv"][k][clean],atol=1e-5)
            np.testing.assert_array_equal(scene2.blocker(wx,wy,k-1,spec)[clean],
                                          d["occluded"][k][clean])

    def test_context(self):
        d = scene2.render(scene2.recipes("dev")[1])
        stats = scene2.context(d)
        self.assertGreater(stats["context_pairs"],0)
        self.assertTrue(d["ambiguous"].any())
