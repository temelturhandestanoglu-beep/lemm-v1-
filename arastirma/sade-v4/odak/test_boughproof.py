"""Fail closed on diagnostic records that no longer match their source or measurements."""
import unittest
from summary import read
import shiftband,regiontail

class Evidence(unittest.TestCase):
    def test_training(self):
        for module in (regiontail,shiftband):
            doc=read(module.__name__)
            module.verify(doc)
            doc['pins']['test_shiftband.py' if module is shiftband else 'test_regiontail.py']='f'*64
            with self.assertRaises(AssertionError):module.verify(doc)

    def test_no_transfer(self):
        d=read('regiontail')
        self.assertEqual(d['phase'],0)
        self.assertEqual(len(d['reference']),96)
        self.assertEqual(len(d['trials']),8)
        for name,t in d['trials'].items():
            self.assertLessEqual(len(t),4)
            for v in t:
                self.assertEqual(v['passed'],v['solver']['ok'] and v['miss']==0)
                self.assertEqual(v['miss']==0,v['maximum']<0.)
                self.assertEqual(len(v['scores']),7)
                self.assertEqual(len(v['w']),16+regiontail.MODES[name.split('/')[0]])
                self.assertTrue(all(0.<=z<=1. for z in v['w'][16:]))

    def test_measured(self):
        import boughprobe
        d=read('boughprobe')
        d['ordinary']['results']['P']['100']['0']['all']['new'][-1]+=1
        with self.assertRaises(AssertionError):boughprobe.check(d)
