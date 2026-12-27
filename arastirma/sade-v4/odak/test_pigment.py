"""Sekiz renk kuralı, doğrudan pikseller, ikil sınır ve kayıt bütünlüğü."""
import unittest
import pigment as p
import numpy as np


class Pigment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=p.read("pigment")
        cls.x,cls.a,cls.q,cls.n1,cls.n3=np.random.default_rng(22117).uniform(.05,.95,(5,189,3))

    def test_basis(self):
        base=p.colour(self.x,self.a,"base")
        names,m=p.light(self.x,self.a)
        np.testing.assert_array_equal(m,p.sf.features(self.x,self.a,self.q)[1][:,:40])
        self.assertEqual(names,self.d["light"])
        for key in p.KEYS:
            z=p.colour(self.x,self.a,key)
            np.testing.assert_allclose(z.sum(1),0.,atol=1.e-14)
            np.testing.assert_allclose(z.reshape(len(self.x),3,-1,6).sum(2),base,atol=1.e-14)
            np.testing.assert_array_equal(p.colour(self.x,self.x,key),0.)
        with self.assertRaises(ValueError):p.colour(self.x,self.a,"unknown")

    def test_signed_slopes(self):
        for name,item in self.d["experiments"].items():
            x=np.tile(self.x[:6,None,:],(1,4097,1))
            a=np.tile(np.linspace(0.,1.,4097)[None,:,None],(len(x),1,3))
            w=np.array(item["box"]["weights"])[40:]
            # Yalnız aynı kanalı değiştirmek, ortalama çıkarılmadan önceki eğimi geri verir.
            for j in range(3):
                t=x.copy()
                t[:,:,j]=a[:,:,j]
                z=p.colour(x.reshape(-1,3),t.reshape(-1,3),name)
                y=(z[:,j]@w).reshape(len(x),-1)
                slope=np.diff(y,axis=1)*4096.*1.5
                self.assertTrue((slope>=-1.e-9).all()and(slope<=1.+1.e-9).all())

    def test_full_rgb(self):
        x,a,q,n1,n3=self.x,self.a,self.q,self.n1,self.n3
        ref=x,a,q,n1,n3
        m=p.light(x,a)[1]
        for name,item in self.d["experiments"].items():
            z=p.colour(x,a,name)
            g=p.sp.a.gp.block(m,z,ref)
            for k in ("box","free"):
                w=np.asarray(item[k]["weights"])
                y=q+(m@w[:40])[:,None]+z@w[40:]
                score=p.sp.stats(y,x,q,n1,n3)
                rows=np.tile(np.r_[w,np.zeros(4)],(4,1))
                rows[0,-4]=rows[1,-2]=rows[3,-3]=-1.
                np.testing.assert_allclose(np.diag(rows@g@rows.T),score**2,atol=1.e-7,rtol=1.e-10)

    def test_box_certificate(self):
        rng=np.random.default_rng(3154)
        for record in self.d["experiments"].values():
            mats,_=p.sp.setup(np.array(record["grams"]),np.array(self.d["reference"]),"no_loss")
            r=record["box"]
            w,z,lo,hi=[np.array(r[k])for k in ("weights","mixture","lo","hi")]
            h=p.combine(mats,z,lo,hi)
            w[40:]=rng.uniform(0.,1.,len(lo))
            v=np.r_[w,1.]
            mix=z@(mats@v@v)
            expected=mix+hi@(w[40:]-1.)-lo@w[40:]
            self.assertAlmostEqual(v@h@v,expected,places=8)
            self.assertLessEqual(expected,mix+1.e-11)
            self.assertGreaterEqual(expected,r["lower"]-1.e-10)
            self.assertGreater(record["free"]["bound"],0)

    def test_tamper(self):
        d=self.d
        p.verify(d)
        r=d["experiments"]["base"]
        for row,key,value in ((d,"phase",2),(r["free"]["units"],0,-1),(r["free"],"lower",-.1),
               (r["box"]["weights"],40,1.2),(r["box"]["violations"],3,-1.e8),
               (r["box"]["lo"],0,-.2),(r["box"],"upper",.0),(r["box"],"success",True),
               (r["grams"][0][0],2,1.e5)):
            before=row[key]
            try:
                row[key]=value
                with self.assertRaises(AssertionError):p.verify(d)
            finally:row[key]=before


if __name__=="__main__":unittest.main()
