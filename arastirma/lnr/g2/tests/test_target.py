from pathlib import Path
import tempfile
import unittest
import numpy as np
from game_target import assess


class Target(unittest.TestCase):
    def test_identity_and_mismatch(self):
        Path(".work").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=".work") as temp:
            d = Path(temp)
            x = np.arange(4*16*24,dtype=np.uint8).reshape(16,24,4)
            high = x.repeat(2,0).repeat(2,1)
            for key in "XYDB":
                x.tofile(d/f"7{key}.rgba")
            for key in "TU":
                high.tofile(d/f"7{key}.rgba")
            for k in ["frame,tick,w,h,play,on,applied,inputs", "7,88,24,16,1,1,1,4"]:
                with (d/"frames.csv").open("a") as f: print(k,file=f)
            row = assess(d)[0]
            self.assertTrue(row["valid"])
            self.assertLess(row["raw"],1e-7)
            (high+1).tofile(d/"7U.rgba")
            self.assertFalse(assess(d)[0]["valid"])
            high.tofile(d/"7U.rgba")
            (x+1).tofile(d/"7D.rgba")
            self.assertFalse(assess(d)[0]["valid"])
