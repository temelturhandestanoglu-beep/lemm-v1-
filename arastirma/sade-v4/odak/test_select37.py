import unittest
import select37 as s

class Limits(unittest.TestCase):
    def test_tiebreak(self):
        t={n:[0,1,2,3] for n in s.ORDER}
        self.assertEqual(len(t),8)
        self.assertEqual(s.rank(t),'davit')
        t['davit'][3]=4
        self.assertEqual(s.rank(t),'cleat')
        t['mooring']=[0,0,10,500]
        self.assertEqual(s.rank(t),'mooring')
        t['mooring'][0]=1
        self.assertEqual(s.rank(t),'cleat')
        with self.assertRaises(ValueError):s.rank(dict(reversed(list(t.items()))))
        del t['fender']
        with self.assertRaises(ValueError):s.rank(t)
    def test_max(self):
        self.assertEqual(s.combine([1,4,6,10],[3,1,2,9]),[4,5,8,10])
        self.assertEqual(s.combine([0,0,0,7],[1,2,3,9]),[1,2,3,9])
        for x in ([13,0,3,5],[0,-1,2,3],[False,1,1,2],[0,1,1]):
            with self.assertRaises(ValueError):s.combine([0]*4,x)
    def test_replay_events(self):
        d=s.read('drift35a_score')
        r=s.read('drift35a_review')
        self.assertEqual(s.drift(d,r,'cleat'),[3,4783,1218,677])
        self.assertEqual(s.drift(d,r,'davit'),[3,4783,1221,677])
        r['overall']['methods']['davit']['new']['scene_colour']-=1
        with self.assertRaises(ValueError):s.drift(d,r,'davit')
        r['records'].pop(next(iter(r['records'])))
        with self.assertRaises(ValueError):s.drift(d,r,'cleat')
    def test_guard(self):
        for k,v in s.PINS.items():self.assertEqual(s.sha(s.D/k),v)
        self.assertNotIn('mast',s.ORDER)
        self.assertEqual(s.ORDER[-3:],('ballast','fender','mooring'))
if __name__=='__main__':unittest.main()
