import unittest
import numpy as np
import torch
import spatial as s
class Check(unittest.TestCase):
    def test_roundtrip(self):
        for w in [8,16,32]:
            m=s.Net(w)
            x=torch.rand(2,3,11,9)
            self.assertTrue(torch.equal(s.decode(s.encode(m))(x),m(x)))
            damaged=bytearray(s.encode(m))
            damaged[-6]^=4
            for b in (damaged,damaged[:12],b'LNM1'*320):
                with self.assertRaises(ValueError):
                    s.decode(b)
    def test_phase(self):
        m=s.Net(8)
        x=torch.rand(2,3,15,13)
        p=torch.nn.functional.pad(x,(3,1,2,2),mode='replicate')
        self.assertLess(float((m(x)-m(p)[:,:,2:17,3:16])[:,:,2:-2,2:-2].abs().max().detach()),1e-6)
