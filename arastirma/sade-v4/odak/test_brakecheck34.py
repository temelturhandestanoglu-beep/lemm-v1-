"""Sentetik geçişler ve sabit Harbor adresleri. Yeni çekim açmaz."""
import argparse
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest

import numpy as np

path_before=list(sys.path)
C=SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name("brakecheck34.py"))))
path_after=list(sys.path)


class BrakeCheck(unittest.TestCase):
    def test_color_and_control(self):
        # V3 nötr değişiyor. Adayın olay ve temiz renk sıçramaları birbiriyle aynı.
        v=np.zeros((2,3,1,3),np.uint8)
        v[:,1:]=5
        q=v.copy()
        q[:,1,0,0]+=2
        q[:,2,0,0]+=3
        cols,rgb=C.columns(q,v,v)
        self.assertEqual(cols["scene_jump"].ravel().tolist(),[True,False])
        self.assertEqual(cols["control_jump"].ravel().tolist(),[True,False])
        self.assertEqual(cols["also_clean"].ravel().tolist(),[True,False])
        self.assertFalse(cols["paired_jump"].any())
        self.assertFalse(cols["energy"].any())
        self.assertFalse(cols["scene_rgb_jump"][0,0])
        row=C.reduce(cols,rgb,np.ones((2,1),bool))
        self.assertEqual([row[k] for k in ("n","endpoints","event_changed","control_changed")],[2,3,2,2])

    def test_signed_and_different_denominators(self):
        v=np.zeros((2,2,1,3),np.uint8)
        v[1,1,0,0]=1
        a=np.zeros_like(v)
        a[:,0,0]=[255,0,0]
        a[0,1,0]=[0,255,0]
        a[1,1,0]=[0,0,0]
        p=C.signals(a)
        self.assertEqual(p["colour"][:,0,0].tolist(),[510,255,255])
        cols,_=C.columns(a,v,v)
        self.assertEqual([int(cols[k][0,0]) for k in ("scene_jump","control_jump","paired_jump")],[1,0,0])
        self.assertEqual(int(cols["energy"][0,0]),255**2)
        self.assertEqual(int(cols["loss"][0,0]),255**2-1)

    def test_replacement(self):
        v=np.zeros((2,2,2,3),np.uint8)
        ref=v.copy()
        ref[0,1,0,0]=2
        q=v.copy()
        q[0,1,1,0]=3
        cols,changes=C.columns(q,ref,v)
        sums=C.reduce(cols,changes,np.ones((1,2),bool))
        self.assertEqual([sums[k] for k in ("scene_gone","scene_added","better","worse","gain","loss")],
                         [1,1,1,1,4,9])
        g=dict(xyz=np.array([[69,108,3],[68,107,3]]),view=np.array([0,0,6,12,17]),
               t=np.array([[3,3]]),brake=np.ones((1,2),bool),same=np.ones((1,2),bool),dark=[True,True])
        peaks=C.worst(g,cols,g["brake"],C.signals(q)["colour"])
        self.assertEqual(peaks["scene_added"]["value"],3)
        self.assertEqual(peaks["loss"]["screen_x"],[56,51])
        self.assertEqual(peaks["gain"]["motion"],[6,5])
        self.assertIsNone(peaks["control_added"])

    def test_world_and_timing(self):
        self.assertEqual(path_before,path_after)
        spec=C.H.R.read(C.H.INPUT)["cases"]
        g=C.geometry("shade/fps24",spec["shade/fps24"])
        self.assertEqual(int(g["brake"].sum()),11029)
        self.assertEqual(int((g["brake"]&g["dark"]&g["same"]).sum()),6856)
        for i,(x,y) in enumerate(C.CENTRES):
            index=np.flatnonzero((g["xyz"][:,:2]==[x,y]).all(-1)).item()
            self.assertEqual(g["brake"][:,index].tolist(),[True,True,False,False,False])
            self.assertEqual(C.interval(g,0,index)["screen_x"],[56+i,51+i])
            self.assertEqual(C.interval(g,1,index)["motion"],[5,1])
            self.assertEqual(C.interval(g,2,index)["motion"],[1,0])

    def test_old_rgb(self):
        # Yalnız iki yerin önceki dar Vulkan izinden hareketi yeniden kur.
        doc=C.H.R.read(C.E/"brakeprobe33.json")
        for r in (doc["records"][0],doc["records"][-1]):
            v=np.stack((r["counts"]["V3"]["event"],r["counts"]["V3"]["control"]))[:,:,None,:]
            for k,data in r["counts"].items():
                q=np.stack((data["event"],data["control"]))[:,:,None,:]
                cols,_=C.columns(q,q,v)
                self.assertEqual(cols["energy"].ravel().tolist(),data["movement"])
                self.assertEqual(bool(cols["scene_jump"][0,0]),k!="V3")

    def test_optional_hashes(self):
        a,b=C.PINS["32a"]
        self.assertEqual(C.parse_pin("32a="+a+":"+b),("32a",(a,b)))
        with self.assertRaises(argparse.ArgumentTypeError):
            C.parse_pin("32a="+a)


if __name__=="__main__":
    unittest.main()
