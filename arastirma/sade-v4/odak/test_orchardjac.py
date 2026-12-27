import unittest
import numpy as np
import orchardjac as j

class MonotonicCarry(unittest.TestCase):
    def test_complete(self):
        # Exhaust integer cells over 17 scalar steps in each direction, with different starting fractions.
        a,b,d=np.meshgrid(np.arange(-16,17)/8.,np.arange(-16,17)/8.,[-1,0,1])
        ok=j.safe(b,d)
        k=j.nearest(a+b)-j.nearest(a)
        fail=(abs(k)>1)|(abs(k+d)>1)
        self.assertFalse(np.any(fail&ok))
        np.testing.assert_array_equal(fail.any(0),(~ok).any(0))

    def test_integer_translate(self):
        x=np.arange(-9,10)/2.
        for add in range(-4,5):np.testing.assert_array_equal(j.nearest(x)+add,j.nearest(x+add))

    def test_six_moves(self):
        t=np.random.default_rng(1544).integers(8,1013,(3,2048,3))/1020.
        for key in j.m.W:
            a=j.output(key,*t)
            for moves in j.bank.MOVES:
                for z in moves:
                    x,p,q=t
                    b=j.output(key,x,p+z[0]/1020.,q+z[1]/1020.)
                    r=j.compare(a,b)
                    self.assertFalse(np.any(r['ideal_colour']))
                    self.assertFalse(np.any(r['safe']&r['ideal_rgb']))

    def test_counterexample(self):
        # Same-sign movement in the channel step and carry can cause an exact two-code jump.
        a=np.array([[33,31,31]])
        self.assertEqual((a+[[1,0,0]]+j.nearest(.51)-(a+j.nearest(.49))).max(),2)
        self.assertFalse(j.safe(.02,1))

    def test_two_axes(self):
        for key,w in j.m.W.items():
            x=np.full((33,3),.5)
            a=np.arange(-16,17)[:,None]*np.array([[1,0,-1]])/255.
            p=x+a
            for s in (-32./255.,0.,32./255.):
                q=x+a+s
                e=j.m.signed(a,w[16:22])
                if key=='fork':e-=j.m.signed(a+(q-x),w[22:])
                c=j.output(key,x,p,q)['c']
                np.testing.assert_array_equal(c,j.nearest(np.rint((q+e)*255.*32768.)/32768.))

    def test_off_grid(self):
        x=np.full((1,3),.5)
        with self.assertRaises(AssertionError):j.output("fork",x,x,x+.125)
