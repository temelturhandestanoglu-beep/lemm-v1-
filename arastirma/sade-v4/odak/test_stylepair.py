"""Kayıtlı ondalıklarda pozitif tanımlılık, vekil olurluluk ve bozulma testleri."""
import unittest
from contextlib import redirect_stdout
from fractions import Fraction as F
from io import StringIO
import numpy as np
import stylepair as s


def exact(mats,units,bound):
    # Ondalık biçimdeki ikinci derece formlara tam kesirli Schur elemesi.
    n=len(mats[0])
    def entry(i,j):
        return sum((F(str(m[i,j]))*w for m,w in zip(mats,units,strict=True)if w),F(0))
    m=[[entry(i,j)for j in range(n)]for i in range(n)]
    m[-1][-1]-=sum(units)*F(bound,s.UNITS)
    assert m==[list(row)for row in zip(*m)]
    while m:
        assert m[0][0]>0
        m=[[r[j]-r[0]*m[0][j]/m[0][0]for j in range(1,len(m))]for r in m[1:]]


class Styles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=s.read("stylepair")
        cls.g,cls.h,cls.b=[np.array(cls.doc[k])for k in ("grams","grey","reference")]

    def test_bounds(self):
        for key,ids in s.CASES.items():
            for mode in ("relative","effects","equal"):
                m,_=s.setup(s.subsample(self.g,ids),self.b,mode)
                r=self.doc["certificates"][key][mode]
                self.assertGreater(r["bound"],0)
                exact(m,r["units"],r["bound"])
        with self.assertRaises(AssertionError):
            exact(m,r["units"],10*s.UNITS)

    def test_slope(self):
        a=np.arange(-255.,256.).reshape(-1,1)/255.
        for mode in ("pooled","no_loss"):
            for r in self.doc["trials"]["signed"][mode]:
                w=np.array(r["weights"])
                self.assertEqual(len(w),22)
                slope=np.diff((s.s.segments(a,"signed")@w[16:]).ravel())*255.
                self.assertGreaterEqual(slope.min(),-1.e-12)
                self.assertLessEqual(slope.max(),1.+1.e-12)

    def test_real_stages(self):
        r=self.doc["trials"]["signed"]["pooled"][-1]
        self.assertTrue(r["passed"])
        for measures in r["measures"].values():
            q=np.array(measures)
            self.assertTrue(np.all(q[:,[0,3]]<self.b[:,[0,3]]))
            z=np.sqrt(np.mean(q*q,axis=0))
            self.assertLess(z[0],7.46)
            self.assertGreater(z[1],14.03)
            self.assertGreater(z[2],1.94)

    def test_zero(self):
        x=np.random.default_rng(21668).uniform(.1,.9,(101,3))
        np.testing.assert_array_equal(s.s.features(x,x,"signed"),0.)
        np.testing.assert_array_equal(s.a.features(x,x,x,"soft"),0.)

    def test_free(self):
        for k in (True,False):
            t=s.ideal(self.g,self.h,k)
            for i,b in enumerate(t):
                n=len(t[0])-16
                use=range(n+4*i,n+4*i+4)
                np.testing.assert_allclose(b[np.ix_(use,use)][-1],[0.,0.,0.,1.])
                self.assertLess(abs(b[:n,n:-4]).max(),1.e-11)
                self.assertGreater(np.linalg.eigvalsh(b).min(),-1.e-8)

    def test_tampering(self):
        d=self.doc
        with redirect_stdout(StringIO()):s.verify(d)
        r=d["trials"]["signed"]["pooled"][-1]
        for container,key,value in (
            (d,"phase",1),(d["reference"][0],0,0.),
            (d["certificates"]["union"]["relative"]["units"],0,-1),
            (d["certificates"]["signed"]["effects"],"bound",100000),
            (d["relaxed"]["free_light"]["relative"]["coords"],0,100.),
            (r["weights"],17,-.25),(r["weights"],2,1.01),
            (r["measures"]["projected"][1],0,800.),
            (r["violations"][2],3,1.),(r,"passed",False)):
            before=container[key]
            try:
                container[key]=value
                with self.assertRaises(AssertionError),redirect_stdout(StringIO()):s.verify(d)
            finally:container[key]=before


if __name__=="__main__":unittest.main()
