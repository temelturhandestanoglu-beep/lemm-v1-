"""Synthetic checks only. No graph or Vulkan invocation."""
import unittest
from unittest.mock import patch
import numpy as np

if __package__:
    from . import score as m
else:
    import score as m


def stats(x,target,v,c,temporal=False):
    vectors = [np.asarray(col,dtype=np.int32) for col in (x,target,v,c)]
    n = len(vectors[0])
    row = {}
    m.extend(row,vectors,(np.arange(n)+4,np.arange(n)+1),"x",4,temporal)
    return m.finish(row)


class Diagnostic(unittest.TestCase):
    def test_effect_not_identity(self):
        row = stats([[24]*3],[[34]*3],[[32]*3],[[24]*3])
        self.assertEqual(row["v3"]["error_sse"],12)
        self.assertEqual(row["v3"]["effect_gain"],0.8)
        self.assertEqual(row["chime"]["effect_gain"],0)
        self.assertEqual(row["chime"]["effect_erased"],1)
        self.assertEqual(row["chime_farther"],1)
        self.assertEqual(row["worst_loss"],dict(t=4,x=1,y=4,axis="x",sse=288))

    def test_signed_effect(self):
        row = stats([[10,0]],[[1,0]],[[19,0]],[[1,0]])
        self.assertEqual(row["v3"]["effect_ratio"],1)
        self.assertEqual(row["v3"]["effect_gain"],-1)
        self.assertEqual(row["v3"]["effect_reversed"],1)
        self.assertEqual(row["chime"]["exact"],1)
        self.assertIsNone(row["worst_loss"])
        self.assertEqual(row["best_gain"]["sse"],324)

    def test_direct_stability(self):
        x = [[22,0]]*3
        row = stats(x,[[22,0],[22,0],[19,0]],x,[[21,0],[24,0],[19,0]],True)
        self.assertEqual(row["direct_stable"],2)
        self.assertEqual(row["v3_stable"],3)
        self.assertEqual(row["new_on_v3"],2)
        self.assertEqual(row["new_on_both"],1)
        self.assertEqual(row["new_on_v3_closer"],1)
        self.assertEqual(row["new_on_v3_farther"],1)
        self.assertEqual(row["v3"]["new_on_direct"],0)
        self.assertEqual(row["chime"]["new_on_direct"],1)

    def test_no_reference_effect(self):
        row = stats([[0,0]],[[0,0]],[[0,0]],[[2,-2]])
        self.assertIsNone(row["v3"]["effect_gain"])
        self.assertIsNone(row["chime"]["effect_ratio"])
        self.assertEqual(row["chime"]["error_sse"],8)
        self.assertIsNone(row["v3"]["peak_error"])

    def test_reject_duplicate_before_reading(self):
        with patch.object(m.d,"run") as call:
            with self.assertRaises(ValueError):
                m.captures("small",["a","a"])
            call.assert_not_called()

    def test_reset_and_slots(self):
        self.assertEqual([m.phase(i) for i in range(8)],["reset"]+["slot1","slot0"]*3+["slot1"])
        with self.assertRaises(ValueError):
            m.measure(*[np.zeros((7,1,1,3),dtype=np.uint8)]*3)

    def test_geometry(self):
        # Build the source and change just one red channel in the first exposed strip.
        src = np.stack([m.s.source(t)[0].astype(np.uint8) for t in range(8)])
        c = src.copy()
        c[1,21,32,0]+=2
        data = m.measure(src,src,c)
        g = data["groups"]
        self.assertEqual(g["rgb/all/pixels"]["chime"]["error_sse"],4)
        self.assertEqual(g["rgb/all/reveal"]["n"],7*8*279)
        self.assertEqual(g["colour/slot1/reveal"]["chime"]["error_sse"],4)
        self.assertEqual(g["rgb/slot0/reveal"]["chime"]["error_sse"],0)
        self.assertEqual(g["rgb/all/edge_boundary"]["n"],73008)
        self.assertEqual(g["rgb/all/edge_interior"]["n"],1200280)
        self.assertEqual(g["rgb/all/contour_step"]["n"],4242)
        self.assertEqual(g["rgb/all/contour_step"]["direct_stable"],4242)
        self.assertEqual(g["rgb/all/wall_step"]["new_on_v3"],0)
        self.assertNotIn("rgb/reset/reveal",g)
        self.assertNotIn("rgb/reset/contour_step",g)
        self.assertEqual(g["rgb/all/pixels"]["worst_loss"]["x"],32)


if __name__=="__main__":
    unittest.main()
