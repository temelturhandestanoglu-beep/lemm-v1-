"""Independent checks for the glint inputs. Never import or execute display models."""
from pathlib import Path
import runpy
from types import SimpleNamespace
import unittest
import numpy as np

G = SimpleNamespace(**runpy.run_path(str(Path(__file__).resolve().with_name("glint_scene.py"))))
PIN = "b08edf2421673e17fb8e8c8a96b0607af8335a9ddcb9d554bdbf8762732d38fe"


class GlintScene(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = {(w,h,r):G.layers(w,h,r) for w,h in G.SIZES for r in G.RATES}

    def test_frozen_content(self):
        result = G.check()
        self.assertEqual(result["sha256"],PIN)
        self.assertEqual((result["cases"],result["frames"],result["pixels"]),(32,1584,1544400))
        for key,n in (("all",655200),("overlap",27920),("glint_hair",12800),
                      ("reveal",12256),("open0",9528),("lit_open0",3656),("final",187200)):
            self.assertEqual(result["counts"][key],n)

    def test_pair_contract(self):
        args = (30,20,40)
        images,motion,zones,_ = self.data[args]
        for pair,a,b in (("lit","event","light"),("dark","character","blank"),("empty","event","blank")):
            x,y,g,h,z = G.draw(*args,pair=pair)
            np.testing.assert_array_equal(x,images[a])
            np.testing.assert_array_equal(y,images[b])
            for name in G.GUIDES:
                np.testing.assert_array_equal(g[name],motion[a][name])
                np.testing.assert_array_equal(h[name],motion[b][name])
            for tag in zones:
                np.testing.assert_array_equal(z[tag],zones[tag])
        with self.assertRaises(ValueError):
            G.draw(45,20,40)
        with self.assertRaises(ValueError):
            G.draw(30,20,60)

    def test_images_and_coverage(self):
        for (w,h,r),(images,guides,zones,d) in self.data.items():
            self.assertEqual(tuple(images),("event","light","character","blank"))
            self.assertEqual(tuple(guides),tuple(images))
            for arr in images.values():
                self.assertFalse(arr.flags.writeable)
                self.assertEqual(arr.shape,(4+7*r//8,h,w,3))
                self.assertTrue(np.isfinite(arr).all() and arr.min()>0. and arr.max()<1.)
                np.testing.assert_array_equal(arr[:4],images["blank"][:4])
            self.assertLess(images["blank"].max()*255.,30.)
            a,hair = d["alpha"],d["hair"]
            self.assertTrue(((0. <= hair) & (hair <= a) & (a <= 1.)).all())
            for mask in (a,hair):
                np.testing.assert_allclose(36.*mask,np.rint(36.*mask),rtol=0.,atol=1.e-13)
            self.assertTrue(((hair > 0.) & (hair < 1./6.) & zones["glint_hair"]).any())
            self.assertFalse(a[:4].any())
            self.assertTrue((a == 1.).any())

    def test_illumination_interaction(self):
        for im,_,z,d in self.data.values():
            a = d["alpha"]
            bare = im["light"]-im["blank"]
            actual = im["event"]-im["character"]
            np.testing.assert_allclose(bare,d["flash"],atol=2.e-16,rtol=0.)
            np.testing.assert_allclose(actual,(1.-a[...,None])*bare,atol=3.e-16,rtol=0.)
            np.testing.assert_array_equal(im["event"][a == 0.],im["light"][a == 0.])
            np.testing.assert_array_equal(im["character"][a == 0.],im["blank"][a == 0.])
            np.testing.assert_array_equal(im["event"][a == 1.],im["character"][a == 1.])
            self.assertTrue((actual[z["glint_hair"]].max(-1)*255. > 1.).all())
            self.assertTrue((a[z["glint_hair"]] < 1.).all())
            self.assertTrue((d["hair"][z["glint_hair"]] > 0.).all())
            self.assertTrue((bare[z["glint_hair"],0] > bare[z["glint_hair"],2]).any())
            self.assertTrue((bare[z["glint_hair"],0] < bare[z["glint_hair"],2]).any())

    def test_deceleration_and_still(self):
        for (w,h,r),(images,motion,z,d) in self.data.items():
            speed = np.linalg.norm(np.diff(d["camera"],axis=0),axis=1)
            move = speed[3:3+r//2]
            self.assertTrue((np.diff(move) < 0.).all() and move.min() > 0.)
            self.assertFalse(speed[3+r//2:].any())
            self.assertTrue(np.diff(d["actor"][3+r//2:],axis=0).any())
            final = np.flatnonzero(z["final"].any((1,2)))
            self.assertEqual(len(final),r//4)
            for name,seq in images.items():
                np.testing.assert_array_equal(seq[final],seq[final-1])
                self.assertFalse(motion[name]["dominant"][final].any())
            self.assertFalse(d["flash"][final].any())
            self.assertTrue(z["final_wall"].any() and z["final_character"].any())

    def test_surface_displacement(self):
        for (w,h,r),(_,guides,z,d) in self.data.items():
            camera,actor = d["camera"],d["actor"]
            wall = np.diff(camera,axis=0,prepend=camera[:1])
            guy = wall-np.diff(actor,axis=0,prepend=actor[:1])
            scale = w/30.
            for name,fields in guides.items():
                self.assertEqual(tuple(fields),("dominant","broken"))
                for mv in fields.values():
                    self.assertEqual(mv.shape,(*z["all"].shape,2))
                    self.assertFalse(mv.flags.writeable)
                    self.assertLess(abs(mv).max(),G.MARGIN)
                mask = d["alpha"] >= .5 if name in ("event","character") else np.zeros_like(z["all"])
                expected = np.where(mask[...,None],guy[:,None,None],wall[:,None,None])*scale
                np.testing.assert_allclose(fields["dominant"],expected,atol=2.e-14,rtol=0.)
                bad = fields["broken"]
                self.assertTrue((bad[z["all"]] != expected[z["all"]]).any())
                np.testing.assert_array_equal(bad*2.,np.rint(bad*2.))
                moving = (abs(bad).max(-1) > 0.)
                # At 30x20/64 every wall shift is below a quarter pixel. The
                # specified half-pixel quantisation then removes it completely.
                zero_wall = (w,h,r) == (30,20,64) and name in ("light","blank")
                self.assertEqual(bool(moving.any()),not zero_wall)
                prev = np.roll(fields["dominant"],1,axis=0)
                want = np.rint(2.*prev)*.5
                y,x = np.indices((h,w))
                want[:,(2*(x//4)+y//3)%7 == 2] = 0.
                if name in ("event","character"):
                    want[(d["alpha"] > 0.) & (d["alpha"] < 1.)] = 0.
                    for a,b in ((1,0),(0,1),(-1,0),(0,-1)):
                        different = mask != mask[:,np.clip(y+a,0,h-1),np.clip(x+b,0,w-1)]
                        want[different] = 0.
                np.testing.assert_array_equal(bad,want)

    def test_masks_and_margin(self):
        for (w,h,r),(_,_,z,d) in self.data.items():
            inside = np.zeros_like(z["all"])
            inside[4:,5:-5,5:-5] = True
            np.testing.assert_array_equal(z["all"],inside)
            for tag,mask in z.items():
                self.assertEqual(mask.dtype,np.bool_)
                self.assertFalse(mask.flags.writeable)
                self.assertTrue(mask[:,7:-7,7:-7].any(),tag)
                self.assertFalse((mask & ~inside).any(),tag)
            np.testing.assert_array_equal(z["final"],z["final_wall"]|z["final_character"])
            np.testing.assert_array_equal(z["all"],z["covered"]|z["clear"])
            np.testing.assert_array_equal(z["overlap"],z["glow"] & z["covered"])
            np.testing.assert_array_equal(z["overlap"],z["glint_edge"]|z["obscured"])

    def test_fixed_coordinate_triplets(self):
        for (w,h,r),(_,_,z,d) in self.data.items():
            covered = d["alpha"] > 0.
            reveal = np.zeros_like(covered)
            triples = np.zeros_like(covered)
            for i in range(4,len(covered)):
                opened = covered[i-1] & ~covered[i]
                reveal[i,5:-5,5:-5] = opened[5:-5,5:-5]
                if i+2 < len(covered):
                    triples[i] = reveal[i] & ~covered[i+1:i+3].any(0)
            np.testing.assert_array_equal(reveal,z["reveal"])
            self.assertGreater(int(reveal.sum()),int(triples.sum()))
            t,y,x = np.where(triples)
            lit = d["flash"][t,y,x].max(-1)*255. > 1.
            for k in range(3):
                for prefix,keep in (("open",np.ones_like(lit)),("lit_open",lit)):
                    tag = prefix+str(k)
                    expected = np.stack((t[keep]+k,y[keep],x[keep]),-1)
                    np.testing.assert_array_equal(np.argwhere(z[tag]),expected)
                    self.assertFalse((z[tag] & covered).any())


if __name__ == "__main__":
    unittest.main()
