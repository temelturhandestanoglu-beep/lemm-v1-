import unittest
import select34 as s
from summary import read

class Selection(unittest.TestCase):
    def test_complete(self):
        z={n:[0,0,0,0]for n in s.ORDER}
        self.assertEqual(s.rank(z),'pawl')
        z['pawl'][3]=1
        self.assertEqual(s.rank(z),'ratchet')
        with self.assertRaises(ValueError):s.rank(dict(reversed(list(z.items()))))
        del z['rudder']
        with self.assertRaises(ValueError):s.rank(z)
    def test_precedence(self):
        z=dict(zip(s.ORDER,[[1,0,0,0],[0,2,0,0],[0,1,2,0],[0,1,1,4],[0,1,1,2],[0,1,1,3]]))
        self.assertEqual(s.rank(z),'skeg')
        z['pawl'][0]=False
        with self.assertRaises(ValueError):s.rank(z)
    def test_opened_controls(self):
        self.assertEqual(s.assess(read('heddle32_review'),'heddle'),[0,17188,5606,1445])
        d=read('pinion31_review')
        self.assertEqual(s.assess(d,'pinion'),d['ranking']['pinion'])
        d['totals']['pinion']['steps']=1
        with self.assertRaises(ValueError):s.assess(d,'pinion')
if __name__=='__main__':unittest.main()
