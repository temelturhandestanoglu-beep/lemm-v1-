"""Yeni görünür yüzeyde kapalı geçmiş hiçbir RGB kanalını değiştiremez."""
import unittest
import numpy as np
import openingmodel as m
from recoverymodel import pic as mature

class OpeningTest(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(6712)
        self.a=rng.uniform(.08,.92,(32,12,3))
        self.b=self.a+rng.uniform(-.05,.05,self.a.shape)
        self.c=self.b+rng.uniform(-.05,.05,self.a.shape)
        self.x=(self.a,self.b,self.c)
        self.history=rng.uniform(-.1,.1,self.a.shape)
    def test_closed(self):
        for slot in (0,1):
            for gap in (0.,.25,1.):
                y=mature(*self.x,slot=slot,past=self.history,gap=gap)['settle']
                for z in m.pic(*self.x,slot=slot,past=self.history,gap=gap).values():
                    np.testing.assert_array_equal(z,y)
    def test_history_independent_on_open(self):
        for slot in (0,1):
            y=m.pic(*self.x,slot=slot,age=1.,past=self.history)
            z=m.pic(*self.x,slot=slot,age=1.,past=-self.history)
            self.assertEqual(len(y),4)
            for name,t in y.items():
                np.testing.assert_array_equal(t,z[name])
                self.assertTrue((t>=0).all() and (t<=1).all())
                self.assertGreater(abs(t-mature(*self.x,slot=slot,age=1.)['settle']).max(),.001)
    def test_no_step(self):
        for slot in (0,1):
            for z in m.pic(self.a,self.a,self.a,slot=slot,age=1.,past=self.history).values():
                np.testing.assert_array_equal(z,self.a)
    def test_full_gap(self):
        base=mature(*self.x,gap=1.)['settle']
        for z in m.pic(*self.x,gap=1.,past=self.history,age=1.).values():
            np.testing.assert_array_equal(z,base)
