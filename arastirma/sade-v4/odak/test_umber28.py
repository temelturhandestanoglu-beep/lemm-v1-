"""Bileşen, saklama ve kayıt denetimleri."""
import json
import unittest
import umber28 as u
from umber28 import np


class TestModel(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(28003)

    def test_split(self):
        v = self.rng.normal(size=(31,17,3))
        neutral,c = u.split(v)
        np.testing.assert_allclose(c.sum(-1),0.,atol=1e-14)
        np.testing.assert_allclose(neutral+c,v,atol=1e-14)
        self.assertAlmostEqual(np.mean(v*v),np.mean(neutral*neutral)+np.mean(c*c))

    def test_zero(self):
        x,h = self.rng.random((2,9,12,3))
        light,colour = u.features(x,x,x,h)
        self.assertEqual(np.count_nonzero(light),0)
        self.assertEqual(np.count_nonzero(colour),0)
        y = u.output(x,x,x,h,self.rng.normal(size=(46,)))
        np.testing.assert_array_equal(x,y)

    def test_channel(self):
        x,p,q,h = self.rng.random((4,97,1))
        light,colour = u.features(*(a.repeat(3,-1) for a in (x,p,q,h)))
        np.testing.assert_allclose(colour,0.,atol=1e-12)
        self.assertEqual(light.shape[-1],24)

    def test_rounding(self):
        q = np.repeat(np.arange(256)[:,None],3,1)/255.
        for sign in (-1,1):
            y = u.rgb8(q+u.protect(q,self.rng.normal(size=q.shape)*100+sign))
            np.testing.assert_array_equal(y==0,q==0)
            np.testing.assert_array_equal(y==1,q==1)

    def test_gram(self):
        batch = self.rng.random((6,4,6,7,3))
        x,p,q,n1,n3,h = batch
        G,nl,nc = u.gram(batch)
        w = self.rng.random(nl+nc)
        a,b = u.features(x,p,q,h)
        d = (a@w[:nl])[...,None]+b@w[nl:]
        vec = np.r_[w,0.,0.,-1.]
        self.assertAlmostEqual(vec@G[0]@vec,np.mean((d-(n3-q)*255)**2),places=8)
        dark = x@np.array([.25,.5,.25])<=.105
        edge = dark & (np.max(abs(x-h),-1)>=5/255.)
        mask = dark.astype(float)+4*edge
        self.assertAlmostEqual(vec@G[1]@vec,np.mean(mask[...,None]*(d-(n3-q)*255)**2),places=8)

    def test_projection(self):
        # Üç dik doğrultu. r=1 küresinde ilk iki koordinat ≥0,5.
        A = np.c_[np.eye(3),np.eye(3)]
        G = np.stack([A.T@A,np.zeros((6,6))])
        flags,w = u.solve(G,1.,np.sqrt(3.),1.)
        self.assertEqual(flags,(True,True))
        np.testing.assert_allclose(w,[.5,.5,np.sqrt(.5)],atol=1e-12)
        self.assertIsNone(u.solve(G,1.,np.sqrt(5.),1.))


class TestEvidence(unittest.TestCase):
    def test_summary(self):
        doc = json.loads(u.OUT.read_text())
        for k,h in doc["sources"].items():
            if not k.endswith(".jpg"):
                self.assertEqual(u.sha(u.D/k),h)
        self.assertEqual(doc["plan"]["phase"],0)
        for section,n,phases in (("train",96,{0}),("known",288,{1,2,3})):
            rows = doc[section]["groups"]
            sites = [(g["style"],i) for g in rows for i in g["ids"]]
            self.assertEqual(len(sites),n)
            self.assertEqual(len(set(sites)),n)
            self.assertTrue(all((i%16+2*(i//16))%4 in phases for s,i in sites))
            result = u.summarize(rows)
            for k,row in result.items():
                saved = doc[section]["summary"][k]
                self.assertEqual({j:saved[j] for j in row},row)
                self.assertEqual(row["clip"],0)
        old = json.loads((u.D/"evidence/still27.json").read_text())["test"]["stored"]["cpu_plum"]
        actual = doc["known"]["summary"]["cpu_plum"]
        for k in ("N1","N3","dark","edge","color"):
            self.assertAlmostEqual(old[k],actual[k],places=10)
        self.assertEqual(old["worse"],actual["N3_vs_V3"]["worse"])
        self.assertEqual(old["worse_N1"],actual["N1_vs_V3"]["worse"])


if __name__=="__main__":
    unittest.main()
