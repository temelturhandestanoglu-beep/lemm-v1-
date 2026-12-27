"""R16F kodları, adım 0 güven üretimi ve değişmeden kalan tüketim için bağımsız denetimler."""
import json
import unittest
import numpy as np
import transportcost as t


class TestTransportCost(unittest.TestCase):
    def test_exact(self):
        h=t.capacity()
        self.assertEqual(h['numeric_values'],1+1023+14*1024+1)
        self.assertEqual(h['interval_codes'],15362)
        self.assertEqual(h['normal_signed'],2*30*1024)
        self.assertFalse(h['negative_zero_less_than_zero'])
        self.assertEqual(t.consume(0x8000)['weight'],t.consume(0)['weight'])
        self.assertNotEqual(t.consume(0xb800)['mix'],t.consume(0x3800)['mix'])
        self.assertNotEqual(t.consume(0x3801)['mix'],t.consume(0x3800)['mix'])

    def test_cut(self):
        # Pozitif sayılarda en büyük aşmayan FP16'yı bağımsız ara.
        v=np.array([0.,2.**-25,2.**-24,2.**-14-2.**-26,2.**-14,.5004,.99999,1.],t.F)
        table=np.arange(0x3c01,dtype=np.uint16).view(np.float16).astype(t.F)
        nearest,cut=t.words(v)
        np.testing.assert_array_equal(cut,np.searchsorted(table,v,side='right')-1)
        self.assertEqual((nearest[5],cut[5]),(0x3801,0x3800))

    def test_witness(self):
        a,b=t.colour(0.),t.colour(1./64.)
        self.assertTrue(a['non_depth_trust']==b['non_depth_trust']==1.)
        self.assertLess(a['max_codes'],3.)
        self.assertGreater(b['max_codes'],3.)
        self.assertEqual(t.depth(t.F(.5625)),.5)
        s=t.sweep()
        self.assertGreater(s['agreed_positive_normal']*2,15362)
        for key,row in s['witnesses'].items():
            u=t.depth(np.array([row['previous']],t.F))
            for bits in t.words(u):
                self.assertEqual(int(bits[0]),int(key,16))

    def test_record(self):
        data=json.loads(t.OUT.read_text())
        self.assertTrue(t.verify(data))
        data['shortage']+=1
        with self.assertRaises(AssertionError):
            t.verify(data)


if __name__=='__main__':
    unittest.main()
