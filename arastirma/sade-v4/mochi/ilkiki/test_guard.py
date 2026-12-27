import unittest
import numpy as np
from test_alici import scene
import guard, region, donors


class GuardChecks(unittest.TestCase):
    def test_proposal_sign_and_ambiguity(self):
        old=np.tile([155,90,72],(128,1)).astype(float)
        def apply(c):
            return guard.proposal(old,np.tile(c,(128,1)))
        self.assertIsNone(apply([0,0,0]))
        self.assertIsNone(apply([1,0,0]))
        self.assertIsNone(apply([2,-1,-1]))
        np.testing.assert_array_equal(apply([4,3,2]),[-1,0,0])
        np.testing.assert_array_equal(apply([-2,1,1]),[1,0,0])
        np.testing.assert_array_equal(guard.proposal(-old,np.tile([-4,-3,-2],(128,1))),[1,0,0])

    def test_boundary_guard_and_input_immutability(self):
        rgb=np.array([[[22,11,9],[21,11,9],[21,14,9]]],dtype='u1')
        z=np.full((1,3),.8)
        d=np.array([[[-1,0,0],[0,0,0],[1,0,0]]])
        self.assertFalse(guard.protect(rgb,rgb,d,z,True).any())
        self.assertTrue(d.any())
        self.assertEqual(guard.protect(rgb,rgb,d,z,False)[0,2,0],1)

    def test_connected_regions(self):
        rgb=np.full((10,24,3),20,dtype='i4')
        rgb[:,12:]=130
        mask=np.ones((10,24),bool)
        z=np.ones(mask.shape,dtype='i4')
        self.assertEqual(sorted(len(y) for y,x in region.components(mask,rgb,z)),[120,120])
        rgb[:]=20
        z[:,8:]=2
        self.assertEqual(sorted(len(y) for y,x in region.components(mask,rgb,z)),[80,160])

    def test_ages_causality_static_colour_and_no_clipping(self):
        for speed in (-5,5):
            raw,v3,flow,z,truth,base=scene(speed)
            images=[raw,v3,flow,z]
            before=[x.copy() for x in images]
            for method in [guard.repair,region.repair,donors.repair]:
                out,changed=method(*images)
                touched=np.any(out!=v3,axis=-1)
                if method==guard.repair:
                    self.assertTrue(touched.any())
                self.assertTrue((changed[touched]==truth[touched]).all())
                self.assertTrue((changed[touched]<=2).all())
                self.assertFalse((changed[~touched]!=0).any())
                self.assertLessEqual(np.max(np.abs(out.astype(int)-v3)),1)
                for t in (1,3,5):
                    shorter,_=method(*(x[:t] for x in images))
                    np.testing.assert_array_equal(shorter,out[:t])
                for bad_flow,bad_z in [(flow*0,z),(flow,z*np.nan),(flow*np.nan,z),(flow,1-z)]:
                    trial,_=method(raw,v3,bad_flow,bad_z)
                    np.testing.assert_array_equal(trial,v3)
                idle,_=method(raw,base,flow,z)
                np.testing.assert_array_equal(idle,base)
                for src,ref in zip(images,before):
                    np.testing.assert_array_equal(src,ref)

    def test_missing_donors(self):
        raw,v3,flow,z,truth,base=scene()
        raw[truth>0]=(31,20,99)
        out,age=guard.repair(raw,v3,flow,z)
        np.testing.assert_array_equal(out,v3)
        self.assertFalse(age.any())


if __name__=='__main__':
    unittest.main()
