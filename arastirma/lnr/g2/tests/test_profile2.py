import unittest
import numpy as np
import profile2 as p


class Profiles(unittest.TestCase):
    def setUp(self):
        self.q,self.mask = p.chart(4.,2.5)
        self.signal = self.q[:,None,:]
        self.region = self.mask[:,None,:]
        self.raw = p.trace(self.signal,self.region)

    def test_motion_and_reference(self):
        self.assertEqual(len(p.C),35)
        np.testing.assert_array_equal(self.q[1:18],self.q[-2:16:-1])
        self.assertAlmostEqual(float(self.raw["width"][0,0]),4.)
        self.assertAlmostEqual(float(self.raw["left_transition"][0,0]),2.)
        np.testing.assert_allclose(self.raw["center"][:,0],p.C,atol=1.e-10)
        image = p.images(p.CASES["metal_narrow"])
        self.assertEqual(image.shape,(37,20,48,3))
        stats = p.measure(image,image,p.CASES["metal_narrow"])
        self.assertEqual(stats["error"]["width"]["max_abs"],0.)
        self.assertEqual(stats["error"]["width"]["n"],35*12)
        self.assertEqual(stats["error"]["width_jump"]["n"],34*12)
        self.assertEqual(stats["outside"]["positive_n"],0)

    def test_offset_and_blur(self):
        shifted = p.trace(np.roll(self.signal,1,-1),self.region)
        np.testing.assert_allclose(shifted["center"]-self.raw["center"],1.)
        np.testing.assert_allclose(shifted["width"],self.raw["width"])
        blur = sum(np.roll(self.signal,i,-1) for i in (-1,0,1))/3
        spread = p.trace(blur,self.region)
        self.assertGreater(np.mean(spread["left_transition"]-self.raw["left_transition"]),.1)

    def test_missing_and_doubled(self):
        y = np.zeros_like(self.signal)
        vanished = p.trace(y,self.region)
        self.assertFalse(np.isfinite(vanished["width"]).any())
        self.assertFalse(np.isfinite(vanished["centroid"]).any())
        self.assertFalse(vanished["runs"].any())
        two = self.signal.copy()
        two[:,:,29] = 1.
        self.assertEqual(p.trace(two,self.region)["runs"][0,0],2)
        image = p.images(p.CASES["metal_narrow"])
        erased = image.copy()
        erased[:-2] = image[-2]
        result = p.measure(image,erased,p.CASES["metal_narrow"])
        self.assertEqual(result["loss_n"],35*12)
        self.assertEqual(result["error"]["width"]["missing_n"],35*12)
        self.assertIsNone(result["error"]["width"]["max_abs"])

    def test_halo_and_contrast(self):
        image = p.images(p.CASES["metal_narrow"])
        y = image.copy()
        y[0,:,16] += .02
        y[0,:,28] -= .03
        diff = p.measure(image,y,p.CASES["metal_narrow"])["outside"]
        self.assertAlmostEqual(diff["positive_peak"],.02)
        self.assertAlmostEqual(diff["negative_peak"],-.03)
        self.assertEqual(diff["positive_n"],12)
        self.assertEqual(diff["negative_n"],12)
        y[-1] = y[-2]
        bad = p.measure(image,y,p.CASES["metal_narrow"])
        self.assertEqual(bad["valid_n"],0)
        self.assertIsNone(bad["error"]["width"]["max_abs"])

    def test_under_sampled_target(self):
        case = p.CASES["plant_tip"]
        image = p.images(case)
        stats = p.measure(image,image,case)
        self.assertLess(stats["error"]["width"]["target_n"],35*12)
        self.assertEqual(stats["error"]["width"]["missing_n"],0)
        self.assertEqual(stats["error"]["center"]["max_abs"],0.)
        image[0,0,0,0] = np.nan
        with self.assertRaises(ValueError):
            p.measure(image,image,case)


if __name__ == "__main__":
    unittest.main()
