import unittest
import numpy as np
import review32 as r

class AgainstPinion(unittest.TestCase):
    def test_distinct_same_total(self):
        z=np.zeros((2,6,3,3),np.uint8)
        a,b=z.copy(),z.copy()
        a[0,1:,0,0]=2
        b[0,3:,1,0]=2
        b[1,2,2,2]=2
        p=r.compare(z,a,b,r.digest(a),r.digest(b),1,1)
        x=r.reduce_rows([dict(changes={'m':{'pinion':p}})],'m')
        self.assertEqual([x[k]for k in ('added','gone','shared')],[1,1,0])
        self.assertEqual(x['changed'],[8,1])
        self.assertEqual((x['lower'],x['higher']),(1,3))
        with self.assertRaises(ValueError):r.compare(z,a,b,r.digest(b),r.digest(a),1,1)
    def test_count(self):
        v=np.zeros((2,6,3,3),np.uint8)
        s=r.digest(v)
        with self.assertRaises(ValueError):r.compare(v,v,v,s,s,0,1)
        with self.assertRaises(ValueError):r.compare(v,v,v[:,1:],s,s,0,0)
if __name__=='__main__':unittest.main()
