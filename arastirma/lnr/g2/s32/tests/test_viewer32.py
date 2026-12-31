import os
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

import viewer32 as v


class ViewerChecks(unittest.TestCase):
    def test_pixel_aligned_split(self):
        a = np.zeros((2,4,3),"u1")
        b = a+128
        out = v.compose(a,b,"A / B",.25)
        np.testing.assert_array_equal(out[:,:1],a[:,:1])
        np.testing.assert_array_equal(out[:,1:],b[:,1:])
        np.testing.assert_array_equal(v.compose(a,b,"A",0),a)
        np.testing.assert_array_equal(v.compose(a,b,"B",0),b)
        self.assertTrue(v.compose(a,b,"Fark",.5).any())
        self.assertFalse(v.compose(a,a,"Fark",.5).any())
        with self.assertRaises(ValueError):
            v.compose(a,b[:1],"B",1)

    def test_score_order_separates_sources(self):
        rows = [v.Clip(str(i),"dev",{},score=s) for i,s in enumerate((.4,.1,.8,.2))]
        rows += [v.Clip("oyun","game",{}),v.Clip("tel","probe",{},score=0.)]
        self.assertEqual(v.ranking(rows),[1,0,2])

    def test_no_external_or_linked_inputs(self):
        for folder in (Path("/tmp"),v.ROOT,v.ROOT/".work/blind",v.ROOT/".work/exam/data"):
            with self.assertRaises(ValueError):
                v.private(folder)
        with self.assertRaises(ValueError):
            v.open_view("unknown",check=True)

    def test_independent_weights_and_sequence(self):
        data = v.open_view("s32",check=True)
        self.assertEqual(data["model"],v.ORIGINAL)
        self.assertEqual(data["clips"],4)
        self.assertEqual(data["ranked"],3)
        self.assertGreater(data["frames"],50)

    def test_geometry_and_errors(self):
        self.assertEqual(v.zoom_box((80,40),(30,20),2,(40,20)),(33,15,48,25))
        self.assertEqual(v.zoom_box((80,40),(30,20),2,(0,0)),(0,0,15,10))
        self.assertEqual(v.zoom_box((80,40),(30,20),2,(80,40)),(65,30,80,40))
        source = np.ones((1,2,3,3),np.float32)
        identity = lambda x:x
        with self.assertRaises(ValueError):
            v.make_clip("bad","dev",source,identity,identity,source,np.zeros((1,2,3),bool),"T")
        with self.assertRaises(ValueError):
            v.rgb(source*np.nan)
        with self.assertRaises(ValueError):
            v.make_clip("bad","dev",source,identity,identity,source[:,:1])
        # Pixel code values must round-trip without a lossy intermediate.
        values = np.broadcast_to(np.arange(256,dtype="u1")[None,None,:,None],(1,1,256,3))
        np.testing.assert_array_equal(values,v.rgb(v.proof.floats(values)))

    def test_reject_synthetic_and_exam_references(self):
        with patch.object(v,"private"):
            for metadata in (dict(split="dev",synthetic=True),dict(split="exam",synthetic=False)):
                with patch.object(v,"read",return_value=metadata),self.assertRaises(ValueError):
                    v.reference(Path("fake"),None,None,None)

    @unittest.skipUnless(os.environ.get("LNR_VIEW_TEST")=="1","requires a display")
    def test_smoke_window(self):
        import tkinter as tk
        clips,record = v.prepare("s32",[])
        root = tk.Tk()
        app = v.View(root,clips,record)
        root.update()
        self.assertGreater(app.factor,1)
        app.seek(1)
        app.zoom(1)
        event = SimpleNamespace(x=app.offset[0]+app.photo.width()//4,y=app.offset[1]+10)
        app.split(event)
        self.assertAlmostEqual(app.fraction,.25,places=2)
        app.pointer(event)
        self.assertIn("sRGB8",app.inspect.get())
        center = app.center
        app.pan_start(event)
        app.pan_move(SimpleNamespace(x=event.x+app.factor,y=event.y))
        self.assertLess(app.center[0],center[0])
        app.flip()
        self.assertEqual(app.mode,"B")
        app.flip()
        self.assertEqual(app.mode,"A")
        app.set_mode("Fark")
        app.pick(1,crop=True)
        app.scrub("3")
        app.step(-1)
        self.assertEqual(app.frame,2)
        app.toggle()
        root.update()
        self.assertIsNotNone(app.photo)
        self.assertEqual(app.index,1)
        app.toggle()
        app.close()


if __name__=="__main__":
    unittest.main()
