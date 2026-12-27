"""Etiket kullanmayan özellikler, diklik ve moment eşitliği için sentetik kontroller."""
import unittest
import forkfit as f
import numpy as np


class ForkTest(unittest.TestCase):
    def setUp(self):
        self.data=tuple(np.random.default_rng(21901).uniform(.18,.82,(5,137,3)))

    def test_identity(self):
        x=self.data[0]
        light,directions=f.features(x,x,x)
        for z in (*light.values(),*directions.values()):
            np.testing.assert_array_equal(z,0.)

    def test_orthogonal(self):
        l,v=f.features(*self.data[:3])
        self.assertEqual(len(f.sets(l,v)),4)
        for key,t in v.items():
            np.testing.assert_allclose(t.sum(1),0.,atol=1.e-12)
        for key in "ab":
            rb,green=v[key+"_rb"],v[key+"_green"]
            np.testing.assert_allclose(rb+green,v[key+"_pass"],atol=1.e-12)
            np.testing.assert_allclose(f.dot(rb,green),0.,atol=1.e-11)

    def test_features_without_net(self):
        x,p,*_=self.data
        l,v=f.features(x,p,x)
        self.assertTrue(np.any(l["a"]!=0.))
        self.assertTrue(np.any(v["b_pass"]!=0.))

    def test_moment(self):
        x,p,q,n1,n3=self.data
        l,v=f.features(x,p,q)
        mat=np.stack([*(np.repeat(z[:,None],3,axis=1)for z in l.values()),*v.values(),
                      *((z-q)*255. for z in (n1,n3,x,p))],-1)
        flat=mat.reshape(-1,mat.shape[-1])
        np.testing.assert_allclose(f.moment(self.data),flat.T@flat/3.,atol=1.e-8,rtol=1.e-12)
        blocks,cache=f.blocks([self.data],(len(l),len(v)))
        ids=[0,3,len(l),len(l)+5]
        w=np.array([.1,-.05,.03,.01])
        scores,_=f.measure(list(f.compact(cache,ids)),w)
        np.testing.assert_allclose(scores["raw"][0],f.raw(blocks[0],ids,w),atol=1.e-10)

    def test_reduced(self):
        q=np.array([[.1,.2,.3],[.6,.7,.8]])
        r=f.colour(np.full_like(q,.3),q,q)
        self.assertEqual((r["reduced"],r["lost_exact"],r["exact"]),(2,2,2))
        self.assertAlmostEqual(r["light"]+r["colour"],np.mean(((q-.3)*255.)**2))


if __name__=="__main__":unittest.main()
