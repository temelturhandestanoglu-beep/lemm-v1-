import unittest
import numpy as np

if __package__:
    from . import contract as c
else:
    import contract as c


class Tests(unittest.TestCase):
    def test_order(self):
        row=dict(call_frames=c.FRAMES,slots=c.SLOTS,stage_order=['input','history','answer'],
                 isolated_record=True,measurements=[[t,1+(t==0),77*(1+(t==0)),t] for t in range(8)])
        c.contract(row,'small')
        with self.assertRaises(ValueError):
            c.contract(row,'silver')
        with self.assertRaises(ValueError):
            c.contract(dict(row,slots=c.SLOTS[::-1]),'small')

    def test_coordinates(self):
        x=np.broadcast_to(np.arange(320),(320,320))
        for r in (2,4,6):
            out=c.align(x,r)
            self.assertTrue((out[c.stripe(r)]==x[c.stripe(r)]-8).all())
            self.assertTrue((out[~c.stripe(r)]==x[~c.stripe(r)]).all())
            self.assertEqual(c.opening(r).sum(),2152)
            self.assertEqual((c.stripe(r-1)&~c.stripe(r)).sum(),2232)
            self.assertEqual(out[20,32+8*r],32+8*r)
        with self.assertRaises(ValueError):
            c.align(x,1)

    def test_mask(self):
        z=np.zeros((2,3,3))
        z[1,2]=(-1.,.5,0.)
        z[0,1]=(2.,0.,0.)
        a=c.stats(z)
        self.assertEqual((a['changed'],a['over_one'],a['xy']),(2,1,[1,0]))
        b=c.stats(z,np.array([[0,0,0],[1,1,1]],bool))
        self.assertEqual((b['n'],b['over_one'],b['xy']),(3,0,[2,1]))
        self.assertIsNone(c.stats(z*0)['xy'])

    def test_wrong_sha(self):
        with self.assertRaises(ValueError):
            c.digest(c.D/'contract.py','bad')


if __name__=='__main__':
    unittest.main()
