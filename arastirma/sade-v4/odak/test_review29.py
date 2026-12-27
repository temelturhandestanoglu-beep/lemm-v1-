import unittest
import numpy as np
import review29 as q

class Review(unittest.TestCase):
    def test_disjoint(self):
        a=np.zeros((2,6,3,3),np.uint8)
        b,c=a.copy(),a.copy()
        b[0,1,1,0]=1
        c[1,1,2,1]=7
        self.assertEqual(q.partition(a,b+c,b,c),[[1,0],[0,1]])
        with self.assertRaises(ValueError):q.partition(a,a,b,c)
        c[0,1,1,2]=9
        with self.assertRaises(ValueError):q.partition(a,b+c,b,c)
    def test_churn(self):
        a=np.zeros((2,6,3,3),np.uint8)
        b,c=a.copy(),a.copy()
        b[0,1:,1,0]=3
        c[0,1:,2,0]=2
        d=q.check_delta(a,b,c,1,1)
        self.assertEqual(d['gone'],d['added'])
        self.assertEqual(sum(d['both']),0)
        with self.assertRaises(ValueError):q.check_delta(a,b,c,0,1)
    def test_weighting(self):
        def make(j,n):
            return dict(n=n,values={k:dict(means=dict.fromkeys(q.KEYS,j if k=='shuttle'else 2.),steps=0,halo=0)
                    for k in ('V3','shuttle')})
        z=q.summarize({'a':make(1.,3),'b':make(3.,1)},'shuttle')
        self.assertEqual(z['means']['mae'],1.5)
        self.assertAlmostEqual(z['means']['temporal'],3.**.5)
        self.assertEqual(z['loss'],['b'])
if __name__=='__main__':unittest.main()
