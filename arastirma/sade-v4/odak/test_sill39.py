import unittest
import numpy as np
import sill39 as s
class Fit(unittest.TestCase):
    def test_linear(self):
        p=np.array([[.2,.2,.2],[-.4,-.4,-.4],[.125,.25,.375]])
        for name in s.NAMES[1:]:np.testing.assert_allclose(s.target(name,p,2*p),2*p.mean(-1))
        np.testing.assert_array_equal(s.target('jamb',p,-p),[0,0,0])
        np.testing.assert_allclose(s.target('lintel',p,-p),-.4*p.mean(-1))
        with self.assertRaises(ValueError):s.target('x',p,p)
    def test_quantized(self):
        rng=np.random.default_rng(3939)
        rgb=rng.random((130000,3),dtype='f')
        q=rng.uniform(-24,24,len(rgb))
        y,d=s.move(rgb,q)
        self.assertTrue((y>=-1e-7).all() and (y<=1+1e-7).all())
        self.assertGreater((d!=0).sum(),30000)
        def out(x,rtz):
            x=np.clip(x,0,1)
            f=x.astype('e')
            if rtz:f=np.where(f.astype('f')>x,np.nextafter(f,np.float16(0)),f)
            return np.rint(f.astype('f')*255)
        for rtz in (False,True):
            np.testing.assert_array_equal(out(y,rtz)-out(rgb,rtz),np.broadcast_to(d[:,None],rgb.shape))
    def test_tie(self):
        x=np.array([[0.,.5,1.],[.5,.5,.5]],dtype='f')
        np.testing.assert_array_equal(s.move(x,[1,1])[0],x)
    def test_body(self):
        for k in s.NAMES[1:]:
            text=s.change(s.WALL+s.ROUTE,k)
            self.assertEqual(text.count('v4_picture('),1)
            for tok in ('@','imageLoad(','imageStore(','texture(','texelFetch(','barrier(','V3'):
                self.assertNotIn(tok,text)
if __name__=='__main__':unittest.main()
