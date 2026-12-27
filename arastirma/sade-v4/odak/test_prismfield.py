"""Prismfield girdi doğruluğu. Karşılaştırma yöntemi veya görüntü dosyası yüklenmez."""
import json
import sys
import unittest
from unittest.mock import patch
import prismfield as b
import numpy as np


class TestPrismfield(unittest.TestCase):
    def test_disjoint_seeds(self):
        specs=list(b.specs())
        self.assertEqual(len(specs),4*8*3*2)
        self.assertEqual(len({r["key"]for r in specs}),len(specs))
        params={s["transform"]for s in specs}
        images={s["image"]for s in specs}
        self.assertEqual(len(images),len(specs))
        self.assertFalse(params&images)
        self.assertEqual(len(params),4*8)
        for u in params:
            self.assertEqual(sum(s["transform"]==u for s in specs),6)

    def test_exact_three_calls(self):
        calls=[]
        def stub(x):
            calls.append(x)
            return x*.5
        x=np.ones((4,6,3),float)
        with patch.object(b,"transform",return_value=stub)as create,patch.object(b,"image",return_value=x):
            key,a,p,q,y=next(b.cases())
        create.assert_called_once()
        self.assertEqual(len(calls),3)
        self.assertIs(x,a)
        for u,v in zip((a,p,q),calls,strict=True):
            self.assertIs(u,v)
            self.assertFalse(u.flags.writeable)
        self.assertFalse(y.flags.writeable)
        np.testing.assert_array_equal(y,.125)

    def test_bounds(self):
        x=np.random.default_rng(404737).uniform(size=(11,13,3))
        x[0,:,:]=0.
        x[-1,:,:]=1.
        for family,base in b.ROOTS.items():
            for i in range(8):
                op=b.transform(family,base+i)
                z=op(x)
                self.assertTrue(np.isfinite(z).all()and (z>=0.).all()and (z<=1.).all())
                np.testing.assert_array_equal(b.transform(family,base+i)(x),z)

    def test_hermite_endpoints(self):
        for k in range(3):
            x=np.full((5,257,3),[.3,.1,.85])
            x[...,k]=np.linspace(0.,1.,257)
            for i in range(8):
                y=b.transform("hermite",b.ROOTS["hermite"]+i)(x)
                np.testing.assert_array_equal(y[:,0,k],0.)
                np.testing.assert_array_equal(y[:,-1,k],1.)
                self.assertTrue((np.diff(y[...,k],axis=1)>0.).all())

    def test_turn(self):
        grey=np.full((13,17,3),.33)
        y=b.rotate(grey,.33,.19,.1)
        np.testing.assert_array_equal(np.ptp(y,axis=-1),0.)
        u=np.array([[[.32,.67,.4]]])
        a=u-u.mean(-1,keepdims=True)
        z=b.rotate(u,.22,.1,.3)
        c=z-z.mean(-1,keepdims=True)
        self.assertGreater(float(np.cross(a,c).sum()),0.)

    def test_spatial_derivatives(self):
        u,v=np.indices((10,13),dtype=float)
        x=np.broadcast_to(((u+2.*v)/50.)[...,None],(10,13,3))
        gx,gy,lap=b.derivatives(x)
        np.testing.assert_allclose(gx[:,1:-1],2./50.,rtol=0.,atol=1.e-14)
        np.testing.assert_allclose(gy[1:-1,:],1./50.,rtol=0.,atol=1.e-14)
        np.testing.assert_allclose(lap[1:-1,1:-1],0.,rtol=0.,atol=1.e-14)
        np.testing.assert_array_equal(gx[:,[0,-1]],0.)
        np.testing.assert_array_equal(gy[[0,-1]],0.)
        x0=np.full((13,13,3),.4)
        x1=x0.copy()
        x1[6,6,0]+=.2
        radius=np.abs(np.indices((13,13))-6).sum(0)
        for family,seed in b.ROOTS.items():
            op=b.transform(family,seed)
            a,c=b.iterate(x0,op),b.iterate(x1,op)
            if family=="spatial":
                self.assertTrue((a[1][radius==1]!=c[1][radius==1]).any())
            for j in range(1,4):
                mask=radius>(j if family=="spatial" else 0)
                np.testing.assert_array_equal(a[j][mask],c[j][mask])

    def test_input_and_immutability(self):
        for spec in list(b.specs())[:6]:
            x=b.image(spec)
            dx=np.max(abs(np.diff(x,axis=1)))
            dy=np.max(abs(np.diff(x,axis=0)))
            if spec["pattern"]=="flat":self.assertTrue(dx==dy==0.)
            else:self.assertGreater(min(dx,dy),.01)
            for z in b.iterate(x,b.transform(spec["family"],spec["transform"])):
                self.assertFalse(z.flags.writeable)
                if spec["pattern"]=="flat":
                    np.testing.assert_allclose(z,z[0,0]+np.zeros_like(z),rtol=0.,atol=1.e-14)

    def test_digest(self):
        x=np.array([.25,.5,.75])
        same=x.astype(">f8")
        self.assertEqual(b.fingerprint(x),b.fingerprint(same))
        same[0]=np.nextafter(.25,1.)
        self.assertNotEqual(b.fingerprint(x)["fp64"],b.fingerprint(same)["fp64"])
        self.assertEqual(b.fingerprint(x)["fixed16"],b.fingerprint(same)["fixed16"])
        self.assertFalse({"stills","axis","orchardmodel","boughmodel","orbitfit"}&sys.modules.keys()
                         if __name__=="__main__"else False)


if __name__=="__main__":unittest.main()
