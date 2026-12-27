import unittest
import numpy as np
import review31 as r

class Compare(unittest.TestCase):
    def test_energy(self):
        a=np.zeros((2,6,2,3),np.uint8)
        b=a.copy()
        a[0,1,0,2]=255
        b[0,3,0,1]=4
        b[1,3,1,0]=2
        d=r.delta(a,b)
        self.assertEqual(d['more'],[0,0,20,20,0])
        self.assertEqual(d['less'],[65025,65025,0,0,0])
        self.assertEqual(d['changed'],[2,1])
        self.assertEqual(r.spot(a[:,:,0])['step'],d['less'])
    def test_rank_order(self):
        x=dict(steps=90,loss=[],halo=1)
        y=dict(steps=1,loss=['light'],halo=0)
        self.assertLess(r.order(x,100),r.order(y,1))
        names=('a','b')
        g=dict(results={n:dict(worst_step=dict(pixel=dict(delta=10)))for n in names})
        self.assertEqual(r.candidate(dict.fromkeys(names,x),{'t':g},names)[0],'a')
        self.assertEqual(r.candidate({'a':y,'b':x},{'t':g},names)[0],'b')
    def test_signed(self):
        a=np.full((2,6,3),255,np.uint8)
        a[0,0,0]=0
        self.assertEqual(r.spot(a)['error'][0],[-255,0,0])
        self.assertEqual(r.spot(a)['step'][0],65025)
if __name__=='__main__':unittest.main()
