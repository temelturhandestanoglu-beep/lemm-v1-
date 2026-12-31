import unittest
import torch
from . import joint


class SharedTests(unittest.TestCase):
    def test_equal_luminance(self):
        x=torch.rand(32,192,7,generator=torch.Generator().manual_seed(391))
        x[:8,:,6]=0
        raw,twin,edited,patch=joint.augment(x)
        self.assertTrue(torch.equal(raw,x[...,:3]))
        self.assertTrue(torch.equal(twin,x[...,3:6]))
        self.assertTrue(torch.equal(edited[:8],raw[:8]))
        self.assertTrue(0<=edited.min() and edited.max()<=1)
        self.assertTrue(0<=patch.min() and patch.max()<=1)
        self.assertGreater(abs(patch-twin).sum().item(),0.)
        w=raw.new_tensor(joint.r.REC)
        self.assertLess(abs(((raw-edited)*w).sum(-1)).max().item(),1e-6)
