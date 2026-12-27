"""Sentetik parlaklık, renk ve açı örnekleri."""
import unittest
import numpy as np
import sectorprobe as s


class Sector(unittest.TestCase):
    def test_decomposition(self):
        target=np.array([[10.,10.,10.],[3.,2.,1.],[3.,2.,1.],[3.,2.,1.]])
        y=np.array([[15.,15.,15.],[1.,2.,3.],[4.,2.,0.],[2.,2.,2.]])
        r=s.parts(y,target)
        np.testing.assert_allclose(r["light"],[25.,0.,0.,0.])
        np.testing.assert_allclose(r["radial"],[0.,0.,2/3,2/3])
        np.testing.assert_allclose(r["turn"],[0.,8/3,0.,0.],atol=1.e-14)

    def test_angle(self):
        a=np.array([[3.,4.],[1.,0.],[2.,0.],[0.,1.]])
        b=np.array([[6.,8.],[0.,1.],[-2.,0.],[1.,1.]])
        np.testing.assert_allclose(s.degrees(a,b),[0.,90.,180.,45.])

    def test_zero_and_exact(self):
        q=np.array([[5.,5.,5.],[8.,5.,9.],[8.,5.,9.],[8.,5.,9.]])
        t=q.copy()
        t[2]=[9.,5.,8.]
        t[3]+=1.
        y=np.full_like(t,5.)
        y[0,0]=7.
        masks=s.groups(q,q,t)
        out=s.describe(y,q,t,masks,np.zeros(4))
        self.assertEqual(out["all"]["angles"]["valid"],0)
        self.assertEqual(out["all"]["counts"]["zeroed"],3)
        self.assertEqual(out["all"]["counts"]["created"],1)
        for k,r in (("exact_q",1),("exact_opp",2),("exact_norm",3)):
            self.assertEqual(out[k]["counts"]["harmful"],r)

    def test_angles_vs_target(self):
        q=np.array([[6.,5.,5.],[6.,5.,5.]])
        t=np.array([[5.,5.,6.],[5.,5.,6.]])
        y=np.array([[5.,5.,6.],[5.,5.,4.]])
        r=s.describe(y,q,t,s.groups(q,q,t),np.zeros(2))["all"]
        self.assertEqual(r["angles"]["moved_better"],1)
        self.assertEqual(r["angles"]["moved_worse"],1)
        self.assertEqual(s.pool([r,r])["angles"]["y"],90.)

    def test_cutoffs(self):
        x=np.array([[4.,0.,0.],[64.,0.,0.],[5.,0.,0.]])
        q=x.copy()
        q[:,0]+=[1.,2.,3.]
        rows=s.groups(x,q,q)
        self.assertEqual(rows["low_x"].tolist(),[True,False,False])
        self.assertEqual(rows["high_x"].tolist(),[False,True,False])
        self.assertEqual(rows["weak_net"].tolist(),[True,True,False])


if __name__=="__main__":
    unittest.main()
