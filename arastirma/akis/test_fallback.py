"""Invariants for the diagnostic variants and current-pair experiments."""
import math
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import fallback as f
import n3_scale as scale
import smooth_probe as smooth


class DiagnosticTests(unittest.TestCase):
    def test_no_change_outside_smooth(self):
        source=smooth.expanded()
        changed=smooth.variant(source,'after')
        self.assertEqual(source.split('void Smooth(')[0],changed.split('void Smooth(')[0])
        before=source.split('void Smooth(')[1]
        after=changed.split('void Smooth(')[1]
        sync='GroupMemoryBarrierWithGroupSync();'
        branch='if (radius == 0)'
        self.assertLess(before.index(branch),before.index(sync))
        self.assertLess(after.index(sync),after.index(branch))
        self.assertEqual(after.count(branch),1)
        self.assertEqual(after.count(sync),before.count(sync))
        # Move only the uniform off path. All code after its return is unchanged.
        off=before[before.index(branch):before.index('    int2 hi = int2(size) - 1;')]
        self.assertIn(off,after)
        self.assertEqual(after[after.index(off)+len(off):],before.split(sync,1)[1])
        self.assertEqual(after[after.index('    int2 hi = int2(size) - 1;'):after.index(sync)],
                         before[before.index('    int2 hi = int2(size) - 1;'):before.index(sync)])

    def test_search_has_same_grid_as_original(self):
        old=f.n.W,f.n.H
        try:
            f.n.W,f.n.H=480,272
            cur=np.random.default_rng(27).random((272,480),dtype='f')
            for dx in (-96,0,80):
                prev=np.roll(cur,(8,dx),axis=(0,1))
                self.assertEqual(scale.global_seed(cur,prev,12,12),(dx,8))
                np.testing.assert_array_equal(f.n.kuresel_kayma(cur,prev)[0,0],(dx,8))
        finally:
            f.n.W,f.n.H=old

    def test_search_support_and_bounds(self):
        cur=np.random.default_rng(28).random((512,768),dtype='f')
        prev=np.roll(cur,-144,1)
        self.assertEqual(scale.global_seed(cur,prev,24,24),(-144,0))
        self.assertLessEqual(abs(scale.global_seed(cur,prev,12,24)[0]),96)
        with self.assertRaises(ValueError):
            scale.global_seed(cur,prev,24,12)
        with self.assertRaises(ValueError):
            scale.global_seed(cur,prev,32,32)

    def test_reprojection(self):
        model=np.array([0.,-.09,0.,0.,0.,0.,math.log(788),0.])
        native=scale.model_at_scale(model,2)
        self.assertAlmostEqual(math.exp(native[6]),1576.)
        self.assertAlmostEqual(math.exp(model[6]),788.)
        uv=f.b.grid(32,64)
        # Coordinates are pixel centres. Half-pixel offsets commute with scaling.
        uv2=tuple((a+.5)/2-.5 for a in uv)
        old=f.n.W,f.n.H
        try:
            f.n.W,f.n.H=64,32
            hi=f.n.kamera_akisi(native,*uv,np.full(uv[0].shape,.5))
            f.n.W,f.n.H=32,16
            lo=f.n.kamera_akisi(model,*uv2,np.full(uv2[0].shape,.5))
            np.testing.assert_allclose(hi,lo*2,atol=1e-5)
        finally:
            f.n.W,f.n.H=old

    def test_no_history_after_cut(self):
        self.assertFalse(f.request(1,0))
        self.assertFalse(f.request(0,.55))
        self.assertTrue(f.request(0,.549))
        flow=np.zeros((32,64,2),'f')
        blank=np.zeros((32,64),'u1')
        for cut,support in [(True,0.),(False,.55)]:
            results=f.choose(blank,blank,f.b.grid(*blank.shape),flow,flow,cut,support,None)
            for key in f.METHODS: np.testing.assert_array_equal(flow,results[key])

    def test_screen_and_patch(self):
        raw=np.zeros((72,128,2),'f')
        raw[...,0]=3
        self.assertFalse(f.moves_one_cell(raw))
        raw[:,64:,0]=5
        self.assertFalse(f.moves_one_cell(raw))
        raw[...,0]=4
        self.assertTrue(f.moves_one_cell(raw))
        proposal=raw.copy()
        proposal[4:9,6:11]=0
        out=f.guarded(raw,proposal,True)
        self.assertEqual(np.any(out!=raw,axis=-1).sum(),1)
        np.testing.assert_array_equal(out[6,8],[0.,0.])
        np.testing.assert_array_equal(f.guarded(raw,proposal,False),raw)

    def test_restore_on_exit(self):
        old=f.n.W,f.n.H,f.n.DERINLIKSIZ,f.n.LIM,f.n.kuresel_kayma
        image=np.zeros((272,480),'u1')
        list(scale.estimate(np.stack([image,image]),limit=320))
        self.assertEqual(old,(f.n.W,f.n.H,f.n.DERINLIKSIZ,f.n.LIM,f.n.kuresel_kayma))

    def test_reversal_without_prior(self):
        frames=np.random.default_rng(17).integers(0,255,(272,480),dtype='u1')
        prev=np.roll(frames,-48,axis=1)
        a=f.fit(prev,frames,1)
        b=f.fit(prev,frames,1)
        self.assertEqual(a,b)
        self.assertEqual(a['shift'],[-48,0])
        self.assertGreater(a['support'],.55)


if __name__=='__main__':
    unittest.main()
