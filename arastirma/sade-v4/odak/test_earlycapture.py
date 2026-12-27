import unittest
import earlycapture as ec
import wallcapture as wc
import numpy as np


class TestAges(unittest.TestCase):
    def test_unchanged(self):
        src='head'+wc.END+ec.MARKER+'tail'
        variants=ec.laws(src)
        self.assertEqual(tuple(variants),ec.NAMES)
        self.assertEqual(variants['plum'],src)
        self.assertEqual(len(set(variants.values())),4)
        for k,text in variants.items():
            self.assertTrue(text.startswith('head'+wc.END) and text.endswith(ec.MARKER+'tail'))
            if k!='plum':self.assertEqual(text.count(ec.GATE),1)
        with self.assertRaises(AssertionError):ec.laws('head')

    def test_two_changes(self):
        p,q,r,s=np.random.default_rng(1929).uniform(.43,.57,size=(4,2048,3))
        for i in (0,1):
            first,a=wc.phase(p,q,r,s,i)
            other,c=wc.phase(p,q,r,s,1-i)
            np.testing.assert_allclose(first+other-p,r,atol=1.e-15,rtol=0.)
            np.testing.assert_allclose(a+c-q,s,atol=1.e-15,rtol=0.)

    def test_harness(self):
        self.assertEqual(ec.NAMES,('plum','fresh','other','whole'))
        self.assertEqual(tuple(ec.record.__globals__['NAMES']),ec.NAMES)
        self.assertEqual(wc.NAMES,('plum','plain','full','phase'))
        self.assertIs(ec.record.__globals__['prepare'].__globals__['laws'],ec.laws)


if __name__=='__main__':
    unittest.main()
