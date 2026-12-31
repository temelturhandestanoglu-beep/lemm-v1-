from pathlib import Path
import os
import sys
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import viewer


class Gallery(unittest.TestCase):
    def test_profile(self):
        a=np.array([[255,0,0],[2,5,4]],"u1")
        b=np.array([[0,1,2],[5,8,2]],"u1")
        np.testing.assert_array_equal(viewer.profile(a,b),[255,3])

    def test_gallery(self):
        import radiance
        model=radiance.HERE/"models/pilot.lnr"
        clips,record=viewer.data(model,[])
        self.assertEqual(len(clips),4)
        self.assertTrue(all(set(("X","S32","G32","Aday")).issubset(c.frames) for c in clips))
        self.assertFalse(any("R" in c.frames for c in clips))
        if os.environ.get("LNR_VIEW_TEST")=="1":
            import tkinter as tk
            root=tk.Tk()
            errors=[]
            root.report_callback_exception=lambda kind,error,trace:errors.append(str(error))
            app=viewer.View(root,clips,record)
            root.update()
            self.assertEqual(len(app.panels),4)
            self.assertGreater(len(app.trace.find_all()),0)
            app.select(viewer.picks(clips)[0])
            app.switch()
            app.set_mode("Fark")
            app.zoom(1)
            root.update()
            self.assertFalse(errors)
            app.close()
