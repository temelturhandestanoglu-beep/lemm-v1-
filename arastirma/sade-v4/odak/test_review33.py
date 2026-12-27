import unittest
import numpy as np
import review33 as q

class Addresses(unittest.TestCase):
    def test_neighbours_in_time(self):
        v=np.zeros((2,6,2,3),np.uint8)
        a,b=v.copy(),v.copy()
        a[0,2,1,1]=4
        b[0,3,1,2]=3
        p=q.changes(v,v,a,b)
        self.assertEqual(p['overlap_rgb'],[0,0])
        self.assertEqual(p['overlap_step'],[1,0])
        self.assertEqual((p['gained'],p['lost'],p['saved'],p['spent']),(2,1,23,9))
        self.assertEqual((p['damage'],p['worse'],p['new_loss'],p['repaired']),(18,2,2,0))
        s=q.total([p,p])
        self.assertEqual(s['spent'],18)
        self.assertEqual(s['overlap_step'],[2,0])
    def test_sign(self):
        v=np.zeros((2,6,2,3),np.uint8)
        a,b=v.copy(),v.copy()
        a[1,1,0,0]=255
        b[0,2,0,0]=255
        p=q.changes(v,a,a,b)
        self.assertEqual((p['new_loss'],p['repaired']),(1,1))
        self.assertEqual(p['damage'],130050)
        with self.assertRaises(ValueError):q.changes(v,a,b,v[:,:4])
    def test_coords(self):
        for case in q.FRAMES:
            coords=q.r.base.r.m.rb.B.coordinates(case.split('/',1)[1])
            a=np.zeros((2,6,len(coords),3),np.uint8)
            j,=np.flatnonzero((coords[:,0]==200)&(coords[:,1]==117))
            a[0,0,j]=[38,0,1]
            u=q.points(case,{'pinion':a})
            self.assertEqual(u['164,121']['pinion']['step'][0],0)
if __name__=='__main__':unittest.main()
