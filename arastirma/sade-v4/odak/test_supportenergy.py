"""Gizlenen katkı, sabit payda ve önceki denetim arayüzü için bağımsız sınamalar."""
import unittest
from unittest.mock import patch
import sys
sys.dont_write_bytecode=True
import supportenergy as s
import numpy as np


class SupportEnergy(unittest.TestCase):
    def setUp(self):
        r=np.random.default_rng(251107)
        self.x=r.uniform(.25,.75,(2,5,7,3))
        self.a,self.b=r.uniform(-.1,.1,(2,*self.x.shape))
        self.p=self.x+self.a
        self.q=self.p+self.b
        self.rgb=(self.x,self.p,self.q)

    def test_mix(self):
        for slot in (0,1):
            x,u,v=s.fake(self.rgb,slot)
            first=self.a if slot==0 else .5*self.a+.3*self.b
            second=self.b if slot==1 else .5*self.b+.3*self.a
            np.testing.assert_allclose(u,x+first,atol=3.e-16,rtol=0.)
            np.testing.assert_allclose(v,x+first+second,atol=3.e-16,rtol=0.)
            z=s.distortion(self.rgb,(x,u,v),slot)
            self.assertEqual(z["fresh_changed_pixels"],0)
            self.assertGreater(z["Q"],0.)
            if slot==1:
                self.assertAlmostEqual(z["P"],z["Q"])

    def test_clipped_observation(self):
        x,p,q=[np.full_like(self.x,v) for v in (1.,.1,.9)]
        damaged=s.fake((x,p,q),1)
        r=s.distortion((x,p,q),damaged,1)
        self.assertGreater(r["fresh"],0.)
        self.assertEqual(r["fresh_changed_pixels"],np.prod(x.shape[:-1]))
        self.assertTrue((damaged[2]==1.).all())

    def test_no_hidden_input(self):
        damaged=s.fake(self.rgb,1)
        def opaque(x,p,q,**kw):
            self.assertIs(p,damaged[1])
            self.assertIs(q,damaged[2])
            self.assertEqual(kw,dict(slot=1,gap=.5,age=0.,change=-1.,usable=False,past=None))
            return p+q
        np.testing.assert_array_equal(s.partial(opaque,damaged,1),damaged[1]+damaged[2])

    def test_direction_and_detail(self):
        p=np.full((32,108,108,3),.5)
        q=p+.125
        z=q.copy()
        z[:,::2,:,0]+=.025
        t=dict(X=p,Q=q,N3=q,N1=p)
        tiles,r=s.measured(z,t,p,q,(p,p,z))
        self.assertEqual(r["live_Q"],0.)
        self.assertAlmostEqual(r["Q"],.025*255/np.sqrt(6.))
        self.assertAlmostEqual(r["N3_colour"],.025*255/2.)
        self.assertGreater(r["shift_detail"],0.)
        self.assertEqual(r["N3_detail"],r["shift_detail"])
        self.assertEqual(r["changed8"],32*54*108)
        np.testing.assert_allclose(tiles["shift"],r["shift"])

    def test_signed_zero(self):
        a=np.zeros_like(self.x)
        b=a.copy()
        b[0,0,0,0]=-0.
        self.assertEqual(s.check_equal(a,b),dict(bits_differ=1,max_codes=0.))
        with self.assertRaises(AssertionError):
            s.check_equal(a,b+.001)

    def test_pair_tolerance(self):
        r=s.paired_shift([1.,3.,2.,1.+1.e-12],[2.,1.,2.,1.])
        self.assertEqual(r,dict(better=1,worse=1))

    def test_audit_interface(self):
        # Discovery imports candidate tests too. Check the entire interface in
        # a fresh interpreter so an earlier import cannot mask a dependency.
        import subprocess
        command=("import sys; assert 'supportmodel' not in sys.modules; "
                 "from test_supportenergy import SupportEnergy; "
                 "assert 'supportmodel' not in sys.modules; "
                 "SupportEnergy()._audit_interface()")
        subprocess.run([sys.executable,"-B","-c",command],cwd=s.D,check=True)

    def _audit_interface(self):
        import jointaudit
        old=s.e.read("energy_spectrum")
        stills=s.e.read("stills_nullspace")
        zero=dict(worse=0)
        result={}
        expected={}
        for n in s.NEW:
            result[n]={}
            expected[n]={}
        # Bilinen Helium satırını kullan. Dört yeni uygulamanın kodu çağrılmaz.
        for part in ("fit","test"):
            rows=old[part]["all"]["methods"]
            for n in s.NEW:
                rows[n]=rows["helium"]
                stills[part][n]=stills[part]["helium"]
                for k in ("X","Q"):
                    count=rows[n]["paired"][k]["lower"]
                    if count:
                        expected[n][part+"/"+k+"_lower"]=count
        mat={k:dict(all=dict(methods={n:dict(rgb=rows[n][k],paired=dict(rgb=zero),introduced=0)
                                      for n in s.NEW})) for k in ("N1","N3")}
        fake={"material_support":dict(targets=mat),"stills_support":stills}
        with patch.dict(jointaudit.groups,support=(""," ".join(s.NEW))),patch.object(jointaudit,"read",fake.__getitem__):
            out=jointaudit.pictures("support",result,old)
        self.assertEqual(result,expected)
        self.assertEqual(tuple(out),s.NEW)
        self.assertNotIn("supportmodel",sys.modules)


if __name__=="__main__":
    unittest.main()
