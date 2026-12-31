import unittest
import numpy as np
import torch
import gmnet as gm
import pnet
from game.proof import codes

class Checks(unittest.TestCase):
    def test_parity(self):
        m=gm.Net(7,0,12)
        rgb=pnet.load(gm.PARENT)
        x=np.random.default_rng(1).random((2,34,62,3),dtype='f')
        d=np.ones(x.shape[:-1],'f')
        v=np.zeros((*d.shape,2),'f')
        raw=gm.encode(m)
        copy=gm.decode(raw)
        self.assertEqual(gm.encode(copy),raw)
        a,b=pnet.pre(rgb,x)
        f=gm.features(x)
        self.assertTrue(torch.equal(f,pnet.features(pnet.r.tensor(x)).permute(0,2,3,1)))
        self.assertTrue(np.array_equal(a,copy.delta(f,torch.zeros((*d.shape,12))).detach().numpy()))
        self.assertTrue(np.array_equal(b,gm.pre(copy,x,d,v,d,d)))
        y=gm.infer(copy,x,d,v,d,d)
        self.assertTrue(np.array_equal(y,pnet.infer(rgb,x)))
        self.assertTrue(np.array_equal(codes(y),codes(b.clip(0,1))))
        with self.assertRaises(ValueError):gm.decode(raw[:-1])
        with self.assertRaises(ValueError):gm.decode(raw[:150]+bytes([raw[150]^7])+raw[151:])
    def test_backward(self):
        n,h,w=1,32,64
        d=np.full((n,h,w),6,'f')
        z=d+2
        v=np.zeros((*d.shape,2),'f')
        v[0,9,20]=(-3,2)
        v[0,9,0]=(-.25,0)
        v[0,4,4]=(.25,.5)
        old=z.copy()
        old[0,4:6,5]=2
        links=list(gm.footprint(v,old,z))
        self.assertEqual(links[0][1][0,9,20],17)
        self.assertEqual(links[0][0][0,9,20],11)
        seen=sum(row[2] for row in links)
        self.assertEqual(seen[0,4,4],.75)
        self.assertEqual(seen[0,9,20],1)
        self.assertEqual(seen[0,9,0],0)
        self.assertEqual(sum(a[2] for a in gm.footprint(v,old,d))[0,9,20],0)
        self.assertEqual(sum(a[2] for a in gm.footprint(v,d*0+2,z)).sum(),0)
    def test_project(self):
        p=gm.raster(np.array([0,0,1,1.]),(2,3,64,32))
        np.testing.assert_allclose(p,[33.5,18.5])
        np.testing.assert_allclose(gm.backward([16,7],[0,0],(64,32),(.25,0),(-.25,0),False),[15.5,7])
        np.testing.assert_allclose(gm.backward([16,7],[-.5,0],(64,32),(.25,0),(-.25,0),True),[15.5,7])
        self.assertIsNone(gm.backward([0,9],[-.25,0],(64,32)))
        self.assertIsNone(gm.backward([0,9],[np.nan,0],(64,32)))
