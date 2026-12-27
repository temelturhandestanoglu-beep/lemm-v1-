"""Yalnız yapay örnekler, eğitim momentleri ve kayıt bozulmaları."""
import unittest
import forkedaxis as f
import numpy as np


class TestForkedAxis(unittest.TestCase):
    def test_reduced(self):
        x,p,q=f.synthetic(1945,173)
        keys,m=f.sf.features(x,p,q)
        for i,k in enumerate(keys):
            if i in f.KEEP:continue
            tag,suffix=k.split("/",1)
            a,b=[m[:,keys.index(prefix+"/"+suffix)]for prefix in ("a","b")]
            self.assertIn(tag,("s","t"))
            np.testing.assert_allclose(m[:,i],b+(a if tag=="s"else -a),atol=1.e-15,rtol=0.)

    def test_grid(self):
        # Tam 1 kod, kırılma ve yarım kodun iki yanında, ters işaretler dahil.
        z=np.arange(-56,57)/510.
        i,j=np.meshgrid(z,z)
        x=np.full((i.size,3),.45)
        p=x+i.reshape(-1,1)
        q=x+j.reshape(-1,1)
        rng=np.random.default_rng(238146)
        w=np.column_stack((np.ones(12),np.zeros(12),np.r_[np.ones(6),np.zeros(6)],
            np.r_[np.zeros(6),np.ones(6)],rng.uniform(size=(12,13))))
        base=f.channel(x,p,q)
        for dp,dq in f.DIRECTIONS.values():
            for sign in (-1,1):
                h=np.array([0.,sign,0.])/255.
                diff=(f.channel(x,p+dp*h,q+dq*h)-base)*255.
                np.testing.assert_array_equal(diff[:,[0,2]],0.)
                value=diff[:,1]@w
                self.assertLessEqual(abs(value).max(),1.+f.EPS)
                self.assertLessEqual(abs(value+sign*dq).max(),1.+f.EPS)

    def test_design(self):
        x,p,q=f.synthetic(4662,73)
        w=np.random.default_rng(208).uniform(-1.,1.,f.N+12)
        w[-12:]=abs(w[-12:])
        def y(p,q):return q+f.output(*f.design(x,p,q),w)
        basic=y(p,q)
        compressed=f.differences((x,p,q))@np.r_[w,1.]
        for i,(dp,dq)in enumerate(f.DIRECTIONS.values()):
            steps=np.concatenate([255.*(y(p+dp*u,q+dq*u)-basic)for u in np.eye(3)/255.])
            np.testing.assert_allclose(abs(steps).max(1),abs(compressed[i]).max(1),atol=f.EPS,rtol=0.)
        w[-6:]=0.
        m,z=f.design(x,p,q)
        expected=(m@w[:f.N])[:,None]+f.sprigfit.features(x,p,"signed")@w[-12:-6]
        np.testing.assert_allclose(f.output(m,z,w),expected,atol=1.e-14,rtol=0.)

    def test_gradient(self):
        q=np.array([-1.1,-.1,.8,1.5])
        val,grad=f.hinge(q)
        self.assertAlmostEqual(val,.065)
        for i,h in enumerate(np.eye(len(q))*1.e-6):
            self.assertAlmostEqual(grad[i],(f.hinge(q+h)[0]-f.hinge(q-h)[0])/2.e-6)

    def test_tamper(self):
        d=f.read("forkedaxis")
        d["trials"]["single/0"][0]["weights"][-1]=1./8192.
        with self.assertRaises(AssertionError):f.verify(d)
        d=f.read("forkedaxis")
        d["independent"]["Q"]["fork/400"]["raw"]["rgb"]["over"]+=1
        with self.assertRaises(AssertionError):f.verify(d)


if __name__=="__main__":unittest.main()
