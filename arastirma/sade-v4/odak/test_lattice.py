import unittest
import numpy as np
from summary import read
import sys

# The historical motion harness temporarily needs its own Eksen search path.
# Do not let it change which model.py subsequent unittest modules resolve.
_previous = sys.path[:]
try:
    import lattice
    import lattice_end
    import lattice_terms
finally:
    sys.path[:] = _previous


class Lattice(unittest.TestCase):
    def test_bank(self):
        self.assertEqual(lattice.scene.check(),lattice.PIN)
        screen=lattice.scene
        for hz in screen.RATES:
            frames=screen.sequence(hz,'drop')
            self.assertTrue(all(not v.any()for _,v,_ in frames))
            self.assertEqual(len(frames),hz+5)

    def test_summary_rejects_swapped(self):
        doc=read('lattice')
        doc['names'][-2:]=doc['names'][-2:][::-1]
        with self.assertRaises(AssertionError):lattice.verify(doc)

    def test_summary_rejects_missing(self):
        doc=read('lattice')
        del doc['cases'][next(iter(doc['cases']))]
        with self.assertRaises(AssertionError):lattice.verify(doc)

    def test_summary_rejects_replaced_measure(self):
        doc=read('lattice')
        doc['groups']['fp16_rgb8/end']['mae_losses'][-1]=0
        with self.assertRaises(AssertionError):lattice.verify(doc)

    def test_flat_error(self):
        r=read('lattice')
        self.assertTrue(all(row['fp16_rgb8']['end']['dt']==[0.]*len(lattice.NAMES) for row in r['cases'].values()))
        self.assertEqual(r['groups']['fp16_rgb8/end']['mae_losses'][-4:],[72]*4)

    def test_colour_swap(self):
        images,a=lattice_end.images()
        self.assertEqual(len(images),4)
        for key in ('old','new'):
            np.testing.assert_array_equal(images[key+'/old'][a==0.],images[key+'/new'][a==0.])
            np.testing.assert_array_equal(images['old/'+key][a==1.],images['new/'+key][a==1.])
        self.assertEqual(lattice_terms.measure(),read('lattice_terms'))
