import unittest
import numpy as np
import ballast37 as b

class Edge(unittest.TestCase):
    def setUp(self):
        self.i=np.array([.04,.6,.91])
        self.j=np.array([.7,.13,.25])
        g=np.array([.75,-.37,.1])
        self.d=g*b.scale(self.j)
        self.f=g*b.scale(self.i)
    def flags(self,t=1.,age=0.,f=None):
        return [b.valid(k,self.i,self.f if f is None else f,self.j,self.d,t,age) for k in b.NAMES[1:]]
    def test_cases(self):
        self.assertEqual(self.flags(.999,2/3),[True,True,True])
        self.assertEqual(self.flags(.998,2/3),[False,True,False])
        self.assertEqual(self.flags(age=.67),[False,True,False])
        self.assertEqual(self.flags(f=-self.f),[True,False,False])
        self.assertFalse(any(self.flags(t=0,f=-self.f)))
    def test_channel(self):
        e=np.array([0.,0.,1/255])
        for sign in (1,-1):
            self.assertTrue(all(self.flags(f=self.f+sign*e*.4999)))
            self.assertEqual(self.flags(f=self.f+sign*e*.5001),[True,False,False])
    def test_reject_invalid(self):
        self.d[0]=1
        self.assertFalse(any(self.flags()))
        self.d[0]=0
        self.j[0]=0
        self.assertFalse(any(self.flags()))
    def test_shader(self):
        for k in b.NAMES[1:]:
            q=b.change(b.QUIET+'\n'+b.GAIN,k)
            self.assertEqual(b.VALID in q,k!='fender')
            self.assertEqual(b.RESIDUAL in q,k!='ballast')
            self.assertEqual(q.count(b.GAIN),1)
            for op in ('V3','imageLoad(','imageStore(','texture(','texelFetch(','barrier('):self.assertNotIn(op,q)
        with self.assertRaises(ValueError):b.change('','other')
if __name__=='__main__':unittest.main()
