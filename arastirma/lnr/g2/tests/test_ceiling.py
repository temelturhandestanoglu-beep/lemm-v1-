import unittest

import numpy as np
import ceiling as c

class Ceiling(unittest.TestCase):
    def test_endpoint_and_identity(self):
        x=np.array([0,255,128,65],dtype='u1')
        q=c.errors(x,x,c.LUT[x],c.LUT[x])
        for k in ('raw','live','ideal','relaxed','quantized'):
            self.assertEqual(q[k],0)
        with self.assertRaises(ValueError):c.errors(x,x[::-1],c.LUT[x],c.LUT[x])

    def test_directions(self):
        x=np.repeat(np.uint8(100),3)
        t=c.LUT[[120,80,90]]
        mean=c.LUT[[110,120,100]]
        q=c.errors(x,x,t,mean)
        self.assertEqual((q['opposite'],q['beyond'],q['stationary']),(1,1,1))

    def test_discrete_minimum(self):
        rng=np.random.default_rng(391)
        x=rng.integers(0,256,77,dtype='u1')
        t=rng.random(77)
        t[0]=c.MID[123]
        mean=rng.random(77)
        q=c.errors(x,x,t,mean)
        a,b=np.minimum(x,c.codes(mean)).astype('i'),np.maximum(x,c.codes(mean)).astype('i')
        for key,pad in [('ideal',0),('relaxed',1),('quantized',256)]:
            total=sum(min(abs(c.LUT[j]-v) for j in range(256) if lo-pad<=j<=hi+pad)
                      for lo,hi,v in zip(a,b,t))
            self.assertAlmostEqual(q[key],total)
