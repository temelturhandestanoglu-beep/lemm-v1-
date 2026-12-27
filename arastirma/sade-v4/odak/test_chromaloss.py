import unittest
import numpy as np
import chromaloss as c

class Colour(unittest.TestCase):
    def test_separate(self):
        v=np.array([8.,0.,0.])
        y=np.array([v,v,v])/255.
        b=y*np.array([1.5,1.5,.5])[:,None]
        t=y*np.array([1.,1.5,1.5])[:,None]
        d=c.compare(y,b,t)
        self.assertEqual(d['reduced'],2)
        self.assertEqual(d['improved'],1)
        self.assertEqual(d['worsened'],1)
        self.assertEqual(d['lost_on_target'],1)
    def test_neutral(self):
        x=np.random.default_rng(7603).uniform(size=(71,1))
        a=x.repeat(3,axis=1)
        self.assertEqual(c.compare(a,a*.9,a)['reduced'],0)
    def test_record(self):
        c.verify(c.read('chromaloss'))
