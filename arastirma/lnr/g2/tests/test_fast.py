import unittest,torch
import fast
class Fast(unittest.TestCase):
    def test_flat_and_bounds(self):
        m=fast.Fast()
        for n in (1,5,31):
            a=torch.rand(2,3,n,7)
            b=m(a)
            self.assertTrue(bool((b>=0).all() and (b<=1).all()))
            x=torch.rand(2,3,1,1).expand_as(a)
            self.assertTrue(torch.equal(m(x),x))
            self.assertTrue(torch.equal(b,fast.decode(fast.encode(m))(a)))
            self.assertLess((m(a.flip(-1)).flip(-1)-b).detach().abs().max().item(),1e-6)
    def test_noise(self):
        with self.assertRaises(ValueError):fast.decode(b'junk')
        buf=bytearray(fast.encode(fast.Fast()));buf[-1]^=1
        with self.assertRaises(ValueError):fast.decode(buf)
