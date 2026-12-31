import unittest
import torch
from learn32 import constrain,prune
from spatial import Net,encode,decode

class Family(unittest.TestCase):
    def test_gray_axis(self):
        torch.manual_seed(391)
        a=Net(32)
        g=torch.rand(3,1,27,29).repeat(1,3,1,1)
        self.assertGreater(float(abs(a(g)-g).max().detach()),.001)
        constrain(a)
        b=decode(encode(a))
        self.assertLess(float(abs(b(g)-g).max().detach()),1e-5)
        x=torch.rand_like(g)
        self.assertGreater(float(abs(b(x)-x).max().detach()),.001)
    def test_transfer(self):
        p=Net(32)
        s=prune(p)
        self.assertEqual(s.w,8)
        self.assertEqual(sum(z.numel() for z in s.parameters()),835)
        self.assertTrue(all(any(torch.equal(a,b) for b in p.first.weight) for a in s.first.weight))
