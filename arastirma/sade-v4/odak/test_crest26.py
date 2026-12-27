import unittest
import numpy as np
import crest26 as c


class Segment(unittest.TestCase):
    def test_axes(self):
        center=np.array([82.,90.,70.])
        q=np.tile(center,(4,1))
        for k in c.NAMES[1:]:self.assertFalse(c.applies(center,q,k))
        q[0]/=3
        self.assertFalse(c.applies(center,q,'pike'))
        self.assertTrue(c.applies(center,q,'crest'))
        self.assertTrue(c.applies(center,q,'filament'))
        q[1]/=1.01
        self.assertTrue(c.applies(center,q,'pike'))
        q[0]=center/2
        self.assertFalse(c.applies(center,q,'filament'))
        q[3,2]+=1
        for k in c.NAMES[1:]:self.assertFalse(c.applies(center,q,k))

    def test_permutations(self):
        rng=np.random.default_rng(23)
        for _ in range(128):
            x=rng.integers(0,256,size=(5,3))
            for k in c.NAMES[1:]:
                y=c.applies(x[0],x[1:],k)
                self.assertEqual(y,c.applies(x[0,::-1],x[[3,4,1,2],::-1],k))
                if y:self.assertTrue((x[0]>=x[1:]).all())

    def test_source(self):
        base='bool goT=false;'+c.r.l.model(c.r.l.template(),'echo').replace('if(all(equal','goT=(all(equal').replace('locT.x)))){','locT.x))));')
        base=c.r.route(base,'keel')
        for k in c.NAMES[1:]:
            shader=c.model(base,k)
            self.assertIn('goT=crest26 || flatR26 ||',shader)
            for op in ('imageStore(', 'imageLoad(', 'barrier(', 'post(', 'colour_at(', 'now_at('):
                self.assertEqual(base.count(op),shader.count(op))


if __name__=='__main__':unittest.main()
