from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import parity32 as p


class Parity(unittest.TestCase):
    def test_plan(self):
        a,b=p.sequences()
        self.assertEqual(a.shape,(1201,3,5,3))
        self.assertTrue(np.array_equal(a[:601],b[:601]))
        self.assertTrue(np.array_equal(a[::50],b[::50]))
        self.assertFalse(np.array_equal(a[601:],b[601:]))
        self.assertTrue(p.causality((a,)*5,(b,)*5)['passed'])
        b[600,0,0]=.123
        self.assertFalse(p.causality((a,)*5,(b,)*5)['passed'])

    def test_srgb(self):
        codes=np.arange(256,dtype='u1')
        np.testing.assert_array_equal(codes,p.encode8(p.decode8(codes)))
        left=np.array([0,1,255],dtype='u1')
        right=np.array([2,2,254],dtype='u1')
        result=p.codes(p.decode8(left),p.decode8(right))
        self.assertEqual(result['max'],2)
        self.assertFalse(result['passed'])

    def test_contribution(self):
        z=np.zeros((2,2))
        values={'center':z,'first':z+1,'second':z-2,'full':z+7}
        result=p.contributions(values)
        self.assertEqual(result['first']['mean'],5)
        self.assertEqual(result['second']['mean'],2)
        self.assertEqual(result['interaction']['mean'],8)

    def test_clipping(self):
        u=np.zeros((3,1,1,3),dtype='f')
        response=(u,u,u+2,u+1)
        parts=p.include_raw(response,u)
        self.assertEqual(parts[-2].max(),2)
        self.assertEqual(parts[-1].max(),1)
        with self.assertRaises(ValueError):
            p.include_raw((u,u,u+2,u),u)

    def test_weight_edits(self):
        spec,path=p.identity.candidate('s32')
        data=path.read_bytes()
        variants={k:p.ablate(data,k) for k in p.VARIANTS}
        self.assertEqual(variants['full'],data)
        self.assertEqual(len(set(variants.values())),5)
        for item in variants.values():
            parsed=p.identity.parse(item)
            self.assertEqual(parsed['params'],spec['params'])
        self.assertEqual(path.read_bytes(),data)
        with self.assertRaises(ValueError):
            p.ablate(data,'invalid')


if __name__=='__main__':
    unittest.main()
