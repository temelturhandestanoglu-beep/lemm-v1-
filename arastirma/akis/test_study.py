"""Offline invariants. Run from the repository with Python -B -I."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import build
import scenes
import score


class StudyTests(unittest.TestCase):
    def test_frozen_inputs(self):
        expected=['15142eb4bf683566797112b1a23d3fa66c1fd5a57d2d8701b21e4878c23440ed',
                  '7203f9ecaaec2da031a50980aa4ddd8695c545389d55ef005e7d8c393177951c']
        for name, wanted in zip(scenes.NEW,expected):
            d=hashlib.sha256()
            for image in scenes.render(name):
                self.assertEqual(image.shape,(1440,2560))
                d.update(image.tobytes())
            self.assertEqual(d.hexdigest(),wanted)

    def test_reversal_and_still_hud(self):
        for t,sign in [(4,1),(5,0),(6,-1)]:
            gt,vis,ids=scenes.reference('turn1440',t)
            self.assertTrue((gt[ids==-2]==0).all())
            self.assertTrue(np.isfinite(gt[vis]).all())
            far=vis & (ids==0)
            if sign:
                self.assertTrue((sign*gt[...,0][far]>10).all())
            else:
                self.assertLess(np.abs(gt[far]).max(),.001)
                self.assertGreater(np.abs(gt[...,0][(ids==2)&vis]).mean(),20)

    def test_parallax(self):
        gt,vis,ids=scenes.reference('pass1440',1)
        near=vis & (ids==1)
        far=vis & (ids==0)
        self.assertGreater(np.median(gt[...,0][near]),2*np.median(gt[...,0][far]))

    def test_model_isolation(self):
        header=(build.HERE/'GpuCamera.h').read_text()
        for forbidden in ('->Map(', 'WaitFor', 'ExecuteCommandLists(', 'HEAP_TYPE_READBACK', 'CopyBufferRegion('):
            self.assertNotIn(forbidden,header)
        self.assertLess(header.index('if (!enabled)'),header.index('cmd->Dispatch(1,1,1)'))
        self.assertLess(header.index('cmd->Dispatch(1,1,1)'),header.index('cmd->Dispatch((w+7)'))
        self.assertIn('cmd->ResourceBarrier',header.split('cmd->Dispatch(1,1,1)')[1].split('cmd->Dispatch((w+7)')[0])

    def test_production_extraction(self):
        with tempfile.TemporaryDirectory() as folder:
            build.generate(Path(folder))
            output=(Path(folder)/'product.h').read_text()
        for token in ('bool RecordFlow(bool realDepth)','bool FlowReady()', 'flowFrames++ >= 6',
                      'OptiFfxOpticalflowContextDispatch(&flowContext, &dispatch)', 'const char* shader = R"('):
            self.assertEqual(output.count(token),1)

    def test_group_reductions_equal_native_widths(self):
        # The only two operations replaced by the optional WARP control.
        rng=np.random.default_rng(5)
        for op,limit in ((np.minimum,2**32-1),(np.add,4096)):
            values=rng.integers(0,limit,size=(4096,64),dtype=np.uint32)
            wave64=op.reduce(values,axis=1)
            wave32=op(op.reduce(values[:,:32],axis=1),op.reduce(values[:,32:],axis=1))
            tree=values.copy()
            for stride in (32,16,8,4,2,1):
                tree[:,:stride]=op(tree[:,:stride],tree[:,stride:2*stride])
            np.testing.assert_array_equal(tree[:,0],wave64)
            np.testing.assert_array_equal(tree[:,0],wave32)

    def test_offscreen_is_distinct_from_periphery(self):
        x,y=score.b.grid(10,10)
        vis=np.ones((10,10),bool)
        outside=(x==0)|(x==5)
        masks=score.groups('turn1440',1,vis,np.zeros_like(x),x,y,outside)
        np.testing.assert_array_equal(masks['outer']|masks['interior'],outside)
        self.assertEqual(int(masks['interior'].sum()),8)


if __name__=='__main__':
    unittest.main()
