import unittest
import numpy as np
import link26 as m


class CheckPair(unittest.TestCase):
    def test_decision(self):
        a=np.array([.12,-.075,.08])
        for k in m.NAMES[1:]:
            self.assertTrue(m.accept(k,.9,.8,.1,a,a))
            self.assertFalse(m.accept(k,.9,.8,1.,a,a))
            self.assertFalse(m.accept(k,.1,.8,0.,a,a))
            self.assertFalse(m.accept(k,.9,.8,.1,a,-a))
            self.assertFalse(m.accept(k,.9,.0,.0,a,a))
            self.assertTrue(m.accept(k,.9,.9,.0,a,a+.001))
            self.assertEqual(m.accept(k,.9,.8,.75,a,a),k!='oath')

    def test_orientation(self):
        a=np.array([.2,.4,-.2])
        b=np.array([.1,.5,-.1])
        for k in m.NAMES[1:]:
            self.assertEqual(m.accept(k,.7,.9,.38,a,b),m.accept(k,.7,.9,.38,b[::-1],a[::-1]))

    def test_injection(self):
        base=m.FLAG+m.START+'initial'+m.END+m.LAST
        for k in m.NAMES[1:]:
            text=m.model(base,k)
            self.assertIn('if(!goT && !pair26',text)
            self.assertIn('shown[other]=wall.its;',text)
            self.assertEqual('shown[pc.slot]=wall.own;'in text,k=='couple')
            self.assertIn('!v4_valid',text)
            for op in ('barrier(', 'imageLoad(', 'imageStore(', 'wall_here(', 'post('):
                self.assertEqual(text.count(op),base.count(op))


if __name__=='__main__':unittest.main()
