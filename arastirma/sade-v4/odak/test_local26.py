import unittest
import numpy as np
import local26 as l

class Test(unittest.TestCase):
    def test_bounds(self):
        staged={(x,y) for lo,hi,left,right in ((-9,-5,0,15),(-4,-1,-4,19),
            (0,15,-9,24),(16,19,-4,19),(20,24,0,15))
            for x in range(left,right+1) for y in range(lo,hi+1)}
        for radius in range(3):
            shapes=l.directions(radius)
            self.assertEqual(len(set(shapes)),8)
            self.assertEqual({(-x,-y)for x,y in shapes},set(shapes))
            for a,b in [(0,0),*shapes]:
                for i,j in l.diamond(radius):
                    for y in range(16):
                        for x in range(16):
                            p=x+a+i,y+b+j
                            self.assertIn(p,staged)
                            self.assertTrue(0<=l.r.position(*p)<1024)
    def test_decision(self):
        x=np.array([.03,.2,.45])
        a=np.array([-.5,.12,.02])
        b=np.array([-.25,.16,.04])
        self.assertTrue(l.permitted(0,x,a*l.scale(x),a,b))
        self.assertTrue(l.permitted(1,x,b*l.scale(x),a,b))
        self.assertFalse(l.permitted(1,x,a*l.scale(x),a,b))
        self.assertFalse(l.permitted(0,x,a*l.scale(x)+[.501/255,0,0],a,b))
    def test_generator(self):
        base=l.model(l.template(),'echo')
        for k in l.NAMES[1:]:
            src=l.model(l.template(),k)
            self.assertEqual('predicted26'in src,k!='domainfix')
            self.assertEqual('matches26('in src,k!='echo')
            self.assertIn('aL<=.75',src)
            self.assertEqual('shadow26'in src,k=='accordfix')
            for op in ('barrier()', 'imageStore(', 'imageLoad(', 'texelFetch(', 'texture('):
                self.assertEqual(src.count(op),base.count(op))

    def test_former_failure(self):
        from summary import read,D,sha
        saved=read('local26stats')['capture']['sources']
        for filename in ('local26.py','test_local26.py'):
            self.assertEqual(saved[filename],sha(D/'evidence/retired26'/(filename+'.txt')))
        self.assertEqual(l.directions(0)[4:],[(9,0),(-9,0),(0,9),(0,-9)])
        self.assertEqual(l.directions(1)[4],(4,0))
        self.assertEqual(l.directions(2)[4],(3,0))

if __name__=='__main__':unittest.main()
