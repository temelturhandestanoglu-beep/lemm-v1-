import unittest,torch,spatial
import opponent32 as op
class Opponent(unittest.TestCase):
    def test_projection(self):
        torch.manual_seed(391)
        g=spatial.Net(32)
        x=torch.rand(3,1,27,31).repeat(1,3,1,1)
        self.assertGreater((g(x)-x).abs().max().item(),.001)
        op.project(g)
        self.assertLess((g(x)-x).abs().max().item(),1e-5)
        z=op.stripes(391,1)
        self.assertGreater((g(z)-z).abs().max().item(),.001)
        self.assertGreater(op.lines(g(z),z).item(),0.)
        self.assertEqual(op.lines(z,z).item(),0.)
        self.assertTrue(torch.equal(op.stripes(391,1),z))
