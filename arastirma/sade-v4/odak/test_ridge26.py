import unittest
import numpy as np
import ridge26 as r


class SurfaceTest(unittest.TestCase):
    def test_flat(self):
        for k in r.NAMES[1:]:
            self.assertEqual(r.gates(k,True,0.,False,0.),(True,True))
            self.assertEqual(r.gates(k,True,.999,True,.0),(True,False))
            self.assertEqual(r.gates(k,True,0.,False,.006),(True,False))

    def test_edges(self):
        self.assertEqual(r.gates('ridge',False,0.,False,0.),(True,False))
        self.assertEqual(r.gates('spoke',False,0.,True,.00001),(True,False))
        self.assertEqual(r.gates('spoke',False,0.,True,.0),(True,True))
        self.assertEqual(r.gates('keel',False,.998,True,.0),(False,False))
        self.assertEqual(r.gates('keel',False,.999,True,.0),(True,False))

    def test_probe(self):
        d=.00650215
        z=.07446289
        i=.00100899
        self.assertGreater(d*r.l.scale(z)/r.l.scale(i),.43)
        y=r.f.estimate('tangent',np.repeat(i,3),np.repeat(z,3),np.repeat(d,3))
        np.testing.assert_array_equal(y,np.repeat(d,3))

    def test_text(self):
        src='bool goT=false;'+r.l.model(r.l.template(),'echo').replace('if(all(equal','goT=(all(equal').replace('locT.x)))){','locT.x))));')
        for k in r.NAMES[1:]:
            out=r.route(src,k)
            self.assertIn('predicted26-obsT',out)
            self.assertIn('pc.slot==1u || aL<=.75',out)
            self.assertEqual('flatR26 || dL==0.' in out,k=='spoke')
            for op in ('imageStore(', 'imageLoad(', 'barrier(', 'texture(', 'post('):
                self.assertEqual(out.count(op),src.count(op))


if __name__=='__main__':unittest.main()
