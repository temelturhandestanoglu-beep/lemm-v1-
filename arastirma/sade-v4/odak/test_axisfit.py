"""Aynı hedef, işaretli komşuluk ve P yönü için küçük denetimler."""
import copy
import json
import unittest
import numpy as np
import axisfit as a


def verify(doc):
    return a.verify(doc)


class AxisFit(unittest.TestCase):
    def test_geometry(self):
        # Düz alan, tek yan, dik iki yan, doğrusal rampa ve iki taraftan çevrili merkez.
        r = a.response
        self.assertEqual(r(0.,0.,0.,0.),0.)
        self.assertEqual(r(1.,0.,0.,0.),0.)
        self.assertEqual(r(-1.,0.,0.,1.),0.)
        self.assertLess(r(-.1,.1,0.,0.),0.)
        self.assertGreater(r(-.1,-.1,0.,0.),0.)
        self.assertAlmostEqual(r(-.1,-.1,0.,0.),-r(-.1,.1,0.,0.))
        pad = np.random.default_rng(18).random((4,10,9,3))
        v = a.texture(pad)
        self.assertEqual(v.shape,(4,8,7))
        self.assertLess(np.max(abs(v)),1.)
        np.testing.assert_allclose(a.texture(pad.transpose(0,2,1,3)),v.transpose(0,2,1))

    def test_p(self):
        x,p,q = np.random.default_rng(19).uniform(.1,.9,(3,32,3))
        phi = np.linspace(-.95,.95,len(x))[:,None]
        base = a.design(x,p,q,phi)
        self.assertEqual(base.shape,(32,3,35))
        for c in range(3):
            for s in (-1,1):
                alt = p.copy()
                alt[:,c] += s/255.
                change = (a.design(x,alt,q,phi)-base)*255.
                np.testing.assert_array_equal(change[:,0],change[:,2])
                np.testing.assert_array_equal(change[:,1],change[:,2])
                self.assertFalse(change[:,:,32:34].any())
                np.testing.assert_allclose(change[:,0,34],-s*2.*phi[:,0]/3.,atol=1.e-12)
        self.assertFalse(a.design(x,x,x,phi).any())

    def test_limit(self):
        # Eşit kanal adımını sınırladıktan sonra R−G değişebilir.
        q = np.array([[0.,.5,.5]])
        d = np.full_like(q,.5/255.)
        diff = 255.*a.limit(q,d)
        self.assertEqual(diff[0,0],0.)
        self.assertEqual(diff[0,1],.5)
        self.assertGreater(a.totals(diff[:,:,None])[1,0],0.)

    def test_record(self):
        doc = json.loads(a.FILE.read_text())
        self.assertTrue(verify(doc))
        for key in ('levels','weights','style'):
            alt = copy.deepcopy(doc)
            row = alt['targets']['7.458']['paired'][-1]
            if key=='levels':
                row['levels'][0] += .01
            elif key=='weights':
                row['axis']['weights'][34] += 1./8192.
            else:
                row['common']['final']['standard'][3] += .001
            with self.assertRaises(AssertionError):
                verify(alt)


if __name__=='__main__':
    unittest.main()
