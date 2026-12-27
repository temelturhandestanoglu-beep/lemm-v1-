"""Geometrinin, imzalı enerji hesabının ve kaydın bağımsız küçük denetimleri."""
import json
import unittest
import patchrisk32 as q
from patchrisk32 import np


def square(n):
    y,x = np.indices((n,n))
    return np.column_stack((x.ravel(),y.ravel(),np.ones(n*n,int)))


class Checks(unittest.TestCase):
    def test_windows(self):
        xyz = square(9)
        j = q.windows(xyz)
        self.assertEqual(j.shape,(25,25))
        self.assertEqual(j[:,12].tolist(),[y*9+x for y in range(2,7) for x in range(2,7)])
        xyz[40,2] = 3
        self.assertEqual(q.windows(xyz).shape,(0,25))
        with self.assertRaises(ValueError):
            q.windows(np.vstack([xyz,xyz[0]]))

    def test_hidden_or_repeated(self):
        xyz = square(9)
        j = q.windows(xyz)
        d = np.full((3,81),-1)
        d[:,40] = [25,24,12]
        w = q.tile_sum(d,j)
        self.assertEqual(w.tolist(),[[1]*25,[0]*25,[-12]*25])
        b = q.coverage(d,j,w)
        self.assertEqual(b["visible"]["harm"],25)
        self.assertEqual(b["hidden"]["harm"],36)
        self.assertTrue(all(z["harm"]==1 and z["distributed_harm"]==0 for z in q.phase_stats(d,xyz,j,w)))
        self.assertEqual(q.regime(d,j,w)["dominant"]["harm"],25)

    def test_grid(self):
        xyz = square(14)
        j = q.windows(xyz)
        d = np.ones((1,len(xyz)),int)
        w = q.tile_sum(d,j)
        for row in q.phase_stats(d,xyz,j,w):
            self.assertEqual((row["n"],row["harm"],row["distributed_harm"]),(4,100,100))
        with self.assertRaises(ValueError):
            q.phase_stats(d,xyz,np.vstack((j,j)),np.hstack((w,w)))

    def test_cancellation(self):
        a = np.array([[[5,0,0]],[[5,0,0]]])
        for p,key in (([[[-4,0,0]],[[4,0,0]]],"angular"),([[[3,0,0]],[[1,0,0]]],"radial")):
            p = np.asarray(p)
            d = q.energy(p)-q.energy(a)
            z = q.terms(a,p)
            self.assertEqual(z.sum(),d.item())
            self.assertTrue(q.classification_from_terms(z)["neither"].item())
            self.assertEqual(q.direction(a,p,d,z)[key+"_neither"]["harm"],d.item())
        self.assertEqual(q.distribution(np.arange(101))["q"],[50,90,99,100])

    def test_terms(self):
        gen = np.random.default_rng(32)
        a,p = (q.signed(gen.integers(0,256,(2,6,100,3),dtype=np.uint8)) for _ in range(2))
        j = q.windows(square(10))
        z = np.stack([q.tile_sum(k,j) for k in q.terms(a,p)])
        def direct(x):
            u = x.astype(np.int64)[:,j].reshape(6,len(j),75)
            return (np.diff(u,axis=0)**2).sum(-1)
        d = direct(p)-direct(a)
        np.testing.assert_array_equal(z.sum(0),d)
        q.direction(a,p,d,z,j)

    def test_older(self):
        a,s,p = map(np.array,([2,1,4,3],[6,2,4,1],[1,2,5,0]))
        z = q.compare(a,s,p)
        self.assertEqual([z[k] for k in ("rescued","vs_prior_lower","vs_prior_higher","unchanged_loss")],[1,2,1,1])
        self.assertEqual(q.compare(a,s,np.array([4,2,5,0]))["still_harm"],2)

    def test_twins(self):
        a = q.event("fringe","warm_near/clear",7,8)
        b = q.event("fringe","warm_near/jitter_offset",14,13)
        self.assertEqual(a,b)
        rows = [dict(case=case,x=x,y=y,frame=3,delta=5,canonical=[*a,3])
                for case,x,y in (("a",7,8),("b",14,13))]
        z = q.repeated(rows,2)
        self.assertEqual(z["canonical"]["unique_support"],25)
        self.assertEqual(z["raw"]["unique_support"],50)

    def test_record(self):
        doc = json.loads(q.OUT.read_bytes())
        q.verify(doc)
        self.assertEqual(doc["summary"]["pixel"]["still_worse"],3)
        first = next(iter(doc["groups"]["orchard"]["records"].values()))
        first["peak"]["matrix"][0][0] += 1
        with self.assertRaises(ValueError):
            q.verify(doc)


if __name__=="__main__":
    unittest.main()
