import unittest, torch
from pnet import Pixel, encode, decode, physical, detached_control

class Gradient(unittest.TestCase):
    def test_mixture(self):
        torch.manual_seed(391)
        m=Pixel(15).double()
        x=torch.rand(24,27,dtype=torch.double)*.5+.2
        x[:,24]=1
        t=x[:,:3]*.83
        z=m.parts(x)
        self.assertGreater(float((z['film']-z['direct']).abs().max().detach()),.001)
        self.assertTrue(((z['gate']>0)&(z['gate']<1)).all())
        # A hard-routed transport target like the old split must fail.
        legacy=detached_control(z,x,t)
        self.assertIsNone(torch.autograd.grad(legacy,m.selector[0].weight,allow_unused=True,retain_graph=True)[0])
        loss=physical(x,z,t)
        loss.backward()
        for p in [m.selector[0].weight,m.selector[-1].weight]:
            self.assertTrue(torch.isfinite(p.grad).all())
            self.assertGreater(float(p.grad.abs().max()),1e-8)
            with torch.no_grad():
                for k in p.grad.abs().flatten().topk(3).indices:
                    a=p.view(-1); saved=a[k].item(); eps=1.e-6
                    a[k]=saved+eps; l=physical(x,m.parts(x),t).item()
                    a[k]=saved-eps; r=physical(x,m.parts(x),t).item()
                    a[k]=saved
                    self.assertAlmostEqual(p.grad.flatten()[k].item(),(l-r)/(2*eps),places=7)
    def test_roundtrip(self):
        a=encode(Pixel(15))
        self.assertEqual(encode(decode(a)),a)
        for v in (a[:-1],a[:36]+b'xyz'+a[39:],a[:-1]+bytes([a[-1]^1])):
            with self.assertRaises(ValueError):decode(v)
