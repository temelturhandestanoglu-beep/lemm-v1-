import unittest
import numpy as np
import rivetsteps27 as r


class Changes(unittest.TestCase):
    def test_same_count_different_site(self):
        a=np.array([[True,False,False],[False,False,True]])
        b=np.array([[False,True,False],[True,False,True]])
        d=r.count(a,b,np.array([True,True,False]))
        self.assertEqual(d['old_only'],[1,0])
        self.assertEqual(d['added'],[1,1])
        self.assertEqual(d['before'],[1,0])
        self.assertEqual(d['after'],[1,1])
if __name__=='__main__':unittest.main()
