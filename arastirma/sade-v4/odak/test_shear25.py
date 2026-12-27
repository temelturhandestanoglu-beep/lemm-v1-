"""Üretim maskesi, sınır değerleri ve bağımsız iki eksenli çözüm."""
import unittest
import numpy as np
import shear25 as s


class Shear(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(2825511)
        self.x=rng.random((1024,5,3))
        self.o=rng.uniform(-.25,.25,self.x.shape)
        self.n=rng.uniform(-.4,.4,self.x.shape)

    def test_matrix(self):
        j=np.clip(self.x+self.o,0.,1.)
        h=self.n
        for method in ("shear","ridge"):
            out=s.slope(method,j,h)
            for m,sample,edit in zip(out,j[:96],h[:96]):
                u=np.column_stack([.5*(sample[k+1]-sample[k]) for k in (1,3)])
                v=np.column_stack([.5*(edit[k+1]-edit[k]) for k in (1,3)])
                c=np.column_stack([sample[0]-.5*(sample[k+1]+sample[k]) for k in (1,3)])
                lam=np.linalg.norm(v)**2+np.linalg.norm(c)**2
                if method=="ridge":
                    ref=v@np.linalg.solve(u.T@u+lam*np.eye(2),u.T)
                else:
                    ref=v@u.T/(np.linalg.norm(u)**2+lam)
                np.testing.assert_allclose(ref,m,rtol=0.,atol=1.e-13)

    def test_symmetry(self):
        for name in s.NAMES[1:]:
            j,h=self.x,self.n
            base=s.slope(name,j,h)
            self.assertLessEqual(np.linalg.norm(base,ord=2,axis=(1,2)).max(),.5+1.e-13)
            for order in ([0,2,1,3,4],[0,4,3,1,2]):
                np.testing.assert_allclose(base,s.slope(name,j[:,order],h[:,order]),atol=1.e-14,rtol=0.)
            perm=[2,0,1]
            np.testing.assert_allclose(base[:,perm][:,:,perm],
                s.slope(name,j[...,perm],h[...,perm]),atol=1.e-14,rtol=0.)

    def test_singular(self):
        a=np.array([[0.,0.,0.],[-1.,0.,0.],[1.,0.,0.],[-2.,0.,0.],[2.,0.,0.]])
        zero=np.zeros_like(a)
        for name in s.NAMES[1:]:
            np.testing.assert_array_equal(s.slope(name,a,zero),0.)
            np.testing.assert_array_equal(s.slope(name,zero,zero),0.)
            np.testing.assert_array_equal(s.slope(name,zero,a),0.)
            np.testing.assert_allclose(s.slope(name,a,a),np.diag([.5,0.,0.]),rtol=0.,atol=1.e-15)

    def test_extremes(self):
        for name in s.NAMES[1:]:
            for i in (0.,1.,.5):
                actual=np.full_like(self.x[:,0],i)
                fresh=self.x[:,0]-actual
                def d(z):return s.transfer(name,self.x,self.o,self.n,actual,fresh,z)
                np.testing.assert_array_equal(d(actual),fresh)
                self.assertTrue(np.isfinite(d(1.-actual)).all())

    def test_constant_normalised_edit(self):
        actual=self.x[:,0]
        gain=np.array([-.3,.6,.1])
        n=s.span(self.x)*gain
        out=s.transfer("gain",self.x,np.zeros_like(n),n,actual,n[:,0],1.-actual)
        np.testing.assert_allclose(out,s.span(1.-actual)*gain,rtol=0.,atol=1.e-14)

    def test_bridge_path(self):
        original="stub"+s.c.CONTROL+s.t.MARK
        laws=s.laws(original)
        self.assertEqual(tuple(laws),s.NAMES)
        self.assertEqual(len(set(laws.values())),4)
        self.assertEqual(laws["plum"],original)
        bridge=s.t.laws(original)["bridge"]
        for name in s.NAMES[1:]:
            law=laws[name]
            piece=s.body(name)
            for token in ("imageStore","imageLoad","texture","texelFetch","barrier","v4_valid","mix("):
                self.assertNotIn(token,piece)
            self.assertEqual(piece.count("seen_at("),5)
            self.assertEqual(piece.count("now_at("),4)
            self.assertEqual(piece.count("post("),2)
            self.assertEqual(law.count("colour_at("),4)
            start,end=law.split(s.GATE+piece+"                    }else{\n")
            end=end.replace("                    }\n                }\n            }\n"+s.t.MARK,
                            "                }\n            }\n"+s.t.MARK)
            self.assertEqual(start+end,bridge)

if __name__=="__main__":unittest.main()
