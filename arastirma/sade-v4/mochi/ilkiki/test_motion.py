import unittest
import numpy as np
from test_alici import scene
from motion_only import expose,repair


class MotionOnly(unittest.TestCase):
    def test_reveal_directions_and_causality(self):
        for speed in (-5,3,5,7):
            raw,v3,flow,_,truth,_=scene(speed)
            age=expose(raw,flow)
            np.testing.assert_array_equal(age,np.where(truth<=2,truth,0))
            out,hit=repair(raw,v3,flow)
            self.assertTrue(hit.any())
            np.testing.assert_array_equal(out[age==0],v3[age==0])
            for t in (1,3,4):
                prefix,_=repair(raw[:t],v3[:t],flow[:t])
                np.testing.assert_array_equal(prefix,out[:t])

    def test_gap_drops_both_ages(self):
        raw,v3,flow,_,truth,_=scene()
        for fill in [0,np.nan,np.inf]:
            bad=flow.copy()
            bad[2:4]=fill
            out,hit=repair(raw,v3,bad)
            np.testing.assert_array_equal(out[2:4],v3[2:4])
            self.assertFalse(hit[2:4].any())
            self.assertFalse((expose(raw,bad)[4]==2).any())
        out,_=repair(raw,v3,None)
        np.testing.assert_array_equal(out,v3)

    def test_cut_flash_unclaimed(self):
        raw,v3,flow,_,_,_=scene()
        altered=raw.copy()
        altered[2:]=255-altered[2:]
        self.assertFalse(expose(altered,flow)[2].any())
        raw[:,0:4,:]=40
        raw[3:,0:4,:]=212
        self.assertFalse(expose(raw,flow)[:,:4].any())
        self.assertFalse(expose(raw,flow*0).any())


if __name__=='__main__':
    unittest.main()
