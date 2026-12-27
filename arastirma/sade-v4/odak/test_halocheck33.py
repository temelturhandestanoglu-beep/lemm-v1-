"""Harbor taşma adımlarını yalnız CPU ve kayıtlı kanıtla sınar."""
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest

import numpy as np

D=Path(__file__).resolve().parent
before=list(sys.path)
C=SimpleNamespace(**runpy.run_path(str(D/"halocheck33.py")))
after=list(sys.path)


class CheckHalo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=C.h.R.read(C.OUT)
        cls.rows=cls.doc["records"]
        cls.case=cls.rows["alt/shade/fps24"]
        cls.hit=cls.case["details"][0]

    def test_pins(self):
        self.assertEqual(before,after)
        for f,p in self.doc["pins"].items():
            self.assertEqual(C.h.R.digest(D/f),p)
        self.assertEqual(self.doc["reference"],"pinion")
        self.assertEqual(self.doc["weights"],[2126,7152,722])
        self.assertEqual(self.doc["unit"],10000)

    def test_signed_strict(self):
        offset=C.halo_sign(np.array([9999,10000,25000,40000,40001]),20000,30000)
        self.assertEqual(offset.tolist(),[-10001,-10000,0,10000,10001])
        self.assertEqual((abs(offset)>C.UNIT).tolist(),[True,False,False,False,True])
        self.assertEqual(C.changes(np.array([True,False]),np.array([False,True])),{"added":1,"gone":1})

    def test_patch(self):
        xyz=np.array([(x,y,3)for y in range(106,109) for x in range(67,70)],np.int32)
        ids,patch=C.windows(xyz)
        self.assertEqual(ids.tolist(),[4])
        self.assertEqual(patch[0].tolist(),list(range(9)))
        pair=np.full((2,6,9,3),[6,7,8],np.uint8)
        pair[0,0,4,0]=0
        self.assertEqual(C.signed(pair,ids,patch)[0,0],-12756)
        pair[1,0,0,0]=0
        self.assertEqual(C.signed(pair,ids,patch)[0,0],0)
        self.assertEqual(len(C.windows(xyz[1:])[0]),0)
        xyz[0,2]=2
        self.assertEqual(len(C.windows(xyz)[0]),0)

    def test_address(self):
        p=self.hit
        self.assertEqual([p[k]for k in ("x","y","index","frame","age")],[69,72,3364,3,1])
        self.assertEqual(C.B.coordinates("shade/fps24")[3364].tolist(),[69,72,3])
        self.assertEqual([f["screen_x"] for f in p["inputs"][:3]],[63,57,52])
        self.assertEqual(p["inputs"][0]["event"]["rgb"],[251,49,89])
        self.assertEqual(p["inputs"][0]["clean"]["rgb"],[12,14,18])
        self.assertTrue(all(f["event"]==f["clean"] and not f["covered"] for f in p["inputs"][1:]))
        self.assertEqual(self.case["edits"]["axle"]["event"],[[69,72,3,1,57,3364,8,7,8,0,7,8]])
        self.assertEqual(self.case["edits"]["axle"]["clean"],[])

    def test_mirror(self):
        p=self.hit["methods"]
        for m in p:
            r,d,e,c=C.signals(np.array([p[m]["event"],p[m]["clean"]],np.uint8))
            for v,k in ((r,"residual"),(d,"step"),(e,"energy"),(c,"colour")):
                self.assertEqual(v.tolist(),p[m][k])
        self.assertEqual([p[m]["signed"]for m in ("V3","pinion","pawl","ratchet","axle")],
                         [0,4252,0,0,-12756])
        self.assertEqual(p["pinion"]["step"][0],[-4,2,1])
        self.assertEqual(p["axle"]["step"][0],[4,2,1])
        self.assertEqual(p["axle"]["energy"],p["pinion"]["energy"])
        self.assertEqual(p["axle"]["control_3x3"],[[6,7,8]]*9)

    def test_no_cancellation(self):
        self.assertEqual(len(self.rows),8)
        self.assertEqual(sum(len(row["details"]) for row in self.rows.values()),1)
        for m,stats in self.doc["totals"].items():
            self.assertEqual(stats["halo_added"],int(m=="axle"))
            self.assertEqual(stats["halo_gone"],0)
            self.assertEqual(stats["raw_added"],int(m=="axle"))
            self.assertEqual(stats["raw_gone"],0)
            for row in self.rows.values():
                s=row["summary"][m]
                for k in ("event","clean"):
                    self.assertEqual(len(row["edits"][m][k]),s[k])
            if m in C.GROUPS["33a"]:
                self.assertEqual((stats["event"],stats["clean"],stats["loss"]),(1,0,0))
                self.assertEqual(stats["gain"],0 if m=="axle" else 12)
                self.assertEqual(stats["jump_added"]+stats["jump_gone"],0)


if __name__=="__main__":
    unittest.main()
