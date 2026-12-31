"""Check the physical controls and replay the pinned open experiment."""
import json
import unittest
import numpy as np
from factors import probe as p


class Factors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases=p.charts()
        cls.report=p.run()

    def test_confounders(self):
        base=self.cases['flat']
        step=self.cases['step']
        self.assertEqual(p.differences(base,step),['d','prev','z'])
        np.testing.assert_array_equal(step[0][:,:p.W//2],step[0][:,p.W//2:][:,::-1])
        self.assertEqual(p.differences(base,self.cases['tint']),['x'])
        self.assertEqual(p.differences(self.cases['sheet'],self.cases['opposed_flat']),['v'])
        self.assertEqual(p.differences(self.cases['shadow_before'],self.cases['shadow_now']),['x'])
        self.assertFalse(self.cases['shadow_now'][2].any())

    def test_projection(self):
        for angle in (52,105):
            v=self.cases['fov'+str(angle)][2]
            ratio=np.tan(np.deg2rad(75/2))/np.tan(np.deg2rad(angle/2))
            np.testing.assert_allclose(v,np.stack((p.U,p.T),-1)*(ratio-1),atol=1e-6)
        np.testing.assert_allclose(self.cases['pan'][2][...,0],-.24*p.W/(12*np.tan(np.deg2rad(37.5))))
        c=self.cases['opposed'][2][...,1]
        np.testing.assert_array_equal(c,np.where(p.U>0,2,-2))

    def test_validity(self):
        self.assertFalse(self.cases['both'][2].any())
        self.assertTrue(np.isnan(self.cases['zero_unknown'][2]).all())
        rows=self.report['pairs']
        self.assertEqual(rows['both-zero_unknown']['changed_geo'],[8,9])
        self.assertEqual(rows['both-prev_unknown']['changed_geo'],[9])
        self.assertEqual(rows['prev_unknown-zero_unknown']['changed_geo'],[8])

    def test_limits(self):
        for item in self.report['saturation']:
            self.assertTrue(item['equal_after'])
            self.assertFalse(item['equal_before'])
        rows=self.report['pairs']
        for key in ('speed4-speed8','opposed-scale0.01','opposed-scale100'):
            self.assertEqual(rows[key]['changed_geo'],[])
            for mode in ('fp32','srgb8'):
                self.assertEqual(rows[key][mode]['core']['peak'],0)
        self.assertEqual(rows['near1-near0.01']['changed_geo'],[9,10])

    def test_replay(self):
        expected=json.loads((p.ROOT/'factors/result.json').read_text())
        self.assertEqual(self.report,expected)
        self.assertFalse(expected['accepted'])
        self.assertTrue(expected['dev'])
        self.assertEqual(len(expected['pairs']),24)
