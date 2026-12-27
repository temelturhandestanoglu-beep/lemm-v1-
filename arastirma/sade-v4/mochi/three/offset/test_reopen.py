import unittest
import numpy as np
import reopen as r

class Timing(unittest.TestCase):
    def test_delay_one(self):
        x=np.zeros((9,320,320,3),dtype=np.uint8)
        f=x.copy()
        f[0,:,:]=200
        f[2,26:295,32:40]=6
        z=r.trim((f,x))
        self.assertEqual(z[0].shape,(8,320,320,3))
        self.assertFalse(z[0][0].any())
        t=r.c.split(z)
        self.assertEqual(t[0]['open'],1)
        self.assertEqual(t[0]['mae'],6)
        self.assertEqual(t[0]['t']+1,2)
    def test_wrong_length(self):
        x=np.zeros((8,320,320,3),dtype=np.uint8)
        self.assertRaises(ValueError,r.trim,(x,x))
    def test_repeat(self):
        a={'blocks':{'orig':{'block_sha256':'a','measurements':[[0]]}}}
        b={'blocks':{'orig':{'block_sha256':'b','measurements':[[0]]}}}
        r.consistent(a,b)
        b['blocks']['orig']['measurements'][0][0]=1
        self.assertRaises(ValueError,r.consistent,a,b)
