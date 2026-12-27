"""Check isolation and preservation using only tiny arithmetic changes."""
import unittest
import numpy as np
import analyze


class TwoFrameAnalysis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.planes=[analyze.sequence(True),analyze.sequence(False)]
        cls.base=[q[0] for q in cls.planes]

    def test_control(self):
        data=analyze.measure("V3",self.planes,self.base,self.base)
        self.assertEqual(data['summary']['n'],58104)
        self.assertEqual(data['first_two']['n'],27976)
        self.assertEqual(data['summary']['mae'],0)
        self.assertEqual(data['summary']['trail'],0)

    def test_no_third_frame_or_control_leak(self):
        # A second stream with DELIBERATELY BAD content, to check the temporal mask.
        data=analyze.measure("depth2",self.planes,self.base,[b+5 for b in self.base])
        self.assertEqual(data['changes'][0]['first'],7*279*8)
        self.assertEqual(data['changes'][0]['second'],6*279*8)
        self.assertEqual(data['changes'][1]['total'],0)
        self.assertEqual(data['first_two']['mae'],5)
        for age in data['ages'][2:]:
            self.assertEqual(age['absolute'],0)
        self.assertGreater(data['steps'][1]['movement'],0)  # return to V3
        self.assertEqual(data['steps'][2]['movement'],0)

    def test_independent_twin(self):
        for p in self.planes:
            source=p[0]
            a=analyze.method("local2",p,source,source+1)
            b=analyze.method("local2",p,source,source+4)
            np.testing.assert_array_equal(a[0],b[0])




class ReturnControl(unittest.TestCase):
    def test_static_surface_and_no_future(self):
        from test_alici import scene
        from last_seen import repair
        for speed in (5,-5,8):
            raw,v3,flow,z,truth,ideal=scene(speed)
            frame,age=repair(raw,v3,flow,z)
            self.assertTrue(np.any(age>0))
            np.testing.assert_array_equal(age[age>0],truth[age>0])
            np.testing.assert_array_equal(frame[age>0],v3[age>0]-1)
            np.testing.assert_array_equal(frame[age==0],v3[age==0])
            for t in range(1,len(raw)):
                short,_=repair(raw[:t],v3[:t],flow[:t],z[:t])
                np.testing.assert_array_equal(short,frame[:t])

    def test_changed_material(self):
        from test_alici import scene
        from last_seen import repair
        raw,v3,flow,z,truth,ideal=scene(5)
        raw[truth>0]+=5
        frame,age=repair(raw,v3,flow,z)
        np.testing.assert_array_equal(frame,v3)


if __name__=='__main__':
    unittest.main()
