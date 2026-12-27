import unittest
import numpy as np
import relay25 as q

class Relay(unittest.TestCase):
    def test_choice(self):
        R=q.LIMIT
        self.assertEqual(q.pick([R+1.e-9,0,0,.0001],[0,1,.8,0],[1,1,1,1]),2)
        self.assertEqual(q.pick([R,0,R],[0,0,0],[1,0,1]),0)
        self.assertEqual(q.pick([0,1],[1,0],[0,1]),-1)
    def test_axis(self):
        a=np.array([.1,.07,-.1])
        for g,v in ((-1,0),(0,0),(.7,.7),(1,1),(2,1)):
            self.assertAlmostEqual(q.position(a,g*a),v,places=12)
        self.assertEqual(q.position(a*0.,a),0.)
    def test_code(self):
        src=q.c.CONTROL+q.t.MARK
        d=q.laws(src)
        self.assertEqual(tuple(d),q.NAMES)
        self.assertEqual(len(set(d.values())),4)
        for k in q.NAMES[1:]:
            s=d[k].split('/* transport */')[1]
            self.assertNotIn('imageLoad',s)
            self.assertNotIn('imageStore',s)
            self.assertEqual(s.count('colour_at('),4)
            self.assertIn('own_at(atL)',s)
            self.assertIn('kL<=8',s)
            self.assertIn('!v4_valid',s)
            self.assertNotIn('mix(',s)
if __name__=='__main__':unittest.main()
