import torch
import unittest
from . import retain


class RetentionTest(unittest.TestCase):
    def test_masked_recolor(self):
        x=torch.rand((24,224,7),generator=torch.Generator().manual_seed(391))
        x[...,6]=x[...,6]>.5
        b=retain.augment(x)
        self.assertEqual(tuple(b.shape),(4,24,224,3))
        self.assertTrue(torch.equal(b[0],x[...,:3]))
        self.assertTrue(torch.equal(b[1],x[...,3:6]))
        self.assertTrue(0<=b.min() and b.max()<=1)
        self.assertEqual(((b[2:]-b[:1]).abs()*(1-x[...,6:7])).max().item(),0.)
        luma=b.new_tensor(retain.r.REC)
        self.assertLess(((b[2:]-b[:1])*luma).sum(-1).abs().max().item(),1e-6)
        self.assertGreater((b[2]-b[3]).abs().max().item(),.1)
